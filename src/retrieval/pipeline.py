import hashlib
import threading
import logging
import time
from collections import OrderedDict
from types import SimpleNamespace

logger = logging.getLogger(__name__)

from src.agents.jd_parser import parse_jd
from src.retrieval.query_builder import build_queries
from src.retrieval.searcher import search_candidates
from src.embedding.reranker import rerank
from src.db.store import get_resumes, get_work_experiences_many, get_certifications_many, get_candidates
from src.ingestion.normalizer import normalize_skills
from src.scoring.eligibility import filter_eligible, funnel_counts
from src.scoring.facets import build_facet_queries, get_raw_facet_scores, compute_composite
from src.scoring.skill_matcher import hybrid_skill_score
from src.scoring.cert_relevance import compute_max_cert_boost
from src.scoring.calibration import calibrate_score, label_score, filter_and_rank
from src.config import RERANK_KEEP_TOP_N, RERANK_BLEND_WEIGHT, SEARCH_CACHE_SIZE, SEARCH_CACHE_TTL_SECONDS
from src.scoring.rerank_blend import blend_rerank_scores

# (company_id, jd_hash, job_posting_id) -> (stored_at, scored pool before threshold/max_results)
_search_cache: OrderedDict[tuple, tuple[float, list[dict]]] = OrderedDict()
_search_cache_lock = threading.Lock()
# company_id -> how many times its pool has changed; lets a search tell whether an upload landed mid-scoring
_pool_versions: dict[str, int] = {}


def search_and_score(
    company_id: str,
    jd_text: str,
    job_posting_id: str = None,
    threshold: float = None,
    max_results: int = None,
) -> list[dict]:
    key = (company_id, hashlib.sha256(jd_text.encode()).hexdigest(), job_posting_id)

    with _search_cache_lock:
        cached = _search_cache.get(key)
        if cached and time.monotonic() - cached[0] < SEARCH_CACHE_TTL_SECONDS:
            _search_cache.move_to_end(key)
            scored = cached[1]
        else:
            scored = None
        pool_version = _pool_versions.get(company_id, 0)

    if scored is None:
        scored = _score_pool(company_id, jd_text, job_posting_id)
        with _search_cache_lock:
            # If the pool changed while scoring, these results may be stale: return them, but don't keep them.
            if _pool_versions.get(company_id, 0) == pool_version:
                _search_cache[key] = (time.monotonic(), scored)
                _search_cache.move_to_end(key)
                while len(_search_cache) > SEARCH_CACHE_SIZE:
                    _search_cache.popitem(last=False)

    # copies, so callers can't alter what's cached
    return filter_and_rank([dict(r) for r in scored], threshold=threshold, max_results=max_results)


def invalidate_search_cache(company_id: str) -> None:
    """Call whenever a company's resume pool changes (upload, delete)."""
    with _search_cache_lock:
        _pool_versions[company_id] = _pool_versions.get(company_id, 0) + 1
        for key in [k for k in _search_cache if k[0] == company_id]:
            del _search_cache[key]


def best_resume_per_candidate(results: list[dict]) -> list[dict]:
    best = {}
    for r in results:
        current = best.get(r["candidate_id"])
        if current is None or r["raw_score"] > current["raw_score"]:
            best[r["candidate_id"]] = r
    return list(best.values())


def _score_pool(company_id: str, jd_text: str, job_posting_id: str = None) -> list[dict]:
    jd = parse_jd(jd_text)
    queries = build_queries(jd)
    resume_ids = list(
        search_candidates(
            company_id,
            queries,
            job_posting_id=job_posting_id,
            min_years=jd.min_years_experience,
            eligible_graduation_years=jd.eligible_graduation_years,
        )
    )
    if not resume_ids:
        return []

    resumes = get_resumes(company_id, resume_ids)
    work_rows = get_work_experiences_many(company_id, resume_ids)

    # Plain objects for the gate, matching by string id so UUID vs str never mismatches.
    resumes_by_id = {str(resume_id): resume for resume_id, resume in resumes.items()}
    work_by_id = {
        str(resume_id): [
            SimpleNamespace(title=w.title, duration_years=w.duration_years, families=w.families)
            for w in rows
        ]
        for resume_id, rows in work_rows.items()
    }

    eligible_ids, gate_results = filter_eligible(resume_ids, resumes_by_id, work_by_id, jd)
    if len(gate_results) < len(resume_ids):
        logger.warning("the gate skipped %d retrieved ids that have no resume row", len(resume_ids) - len(gate_results))
    logger.info(
        "search funnel: jd_family=%s retrieved=%d %s",
        jd.family, len(resume_ids), funnel_counts(gate_results),
    )

    reranked = rerank(company_id, jd.hyde_text, eligible_ids) if eligible_ids else []
    rerank_scores = {str(resume_id): score for resume_id, score in reranked}
    kept_ids = [str(resume_id) for resume_id, _ in reranked[:RERANK_KEEP_TOP_N]]
    if not kept_ids:
        return []

    certifications_by_resume = get_certifications_many(company_id, kept_ids)
    candidates = get_candidates(company_id, [str(resumes_by_id[rid].candidate_id) for rid in kept_ids])
    facet_queries = build_facet_queries(jd)

    results = []
    for resume_id in kept_ids:
        resume = resumes_by_id[resume_id]
        work_experience = work_by_id[resume_id]
        facet_scores = get_raw_facet_scores(company_id, resume_id, facet_queries)

        hybrid = None
        if "skills" in facet_scores:
            hybrid = hybrid_skill_score(
                resume.skills or [],
                jd.required_skills,
                jd.preferred_skills,
                facet_scores["skills"],
            )
            cert_boost = compute_max_cert_boost(certifications_by_resume[resume_id], jd)
            facet_scores["skills"] = hybrid["hybrid_score"] * cert_boost

        scored = compute_composite(facet_scores)

        results.append({
            "resume_id": resume_id,
            "candidate_id": str(resume.candidate_id),
            "candidate_name": candidates[str(resume.candidate_id)].name,
            "raw_score": scored["composite_score"],
            "display_score": calibrate_score(scored["composite_score"]),
            "label": label_score(scored["composite_score"]),
            "facet_scores": scored["facet_scores"],
            "limited_data": scored["limited_data"],
            "skills": sorted(normalize_skills(resume.skills or [])),
            "matched_required": hybrid["matched_required"] if hybrid else [],
            "missing_required": hybrid["missing_required"] if hybrid else [],
            "matched_preferred": hybrid["matched_preferred"] if hybrid else [],
            "work_experience": work_experience,
        })

    results = blend_rerank_scores(results, rerank_scores, RERANK_BLEND_WEIGHT)
    return best_resume_per_candidate(results)


