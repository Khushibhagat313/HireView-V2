from src.embedding.embedder import embed_query, embed_documents
from src.config import FIELD_MATCH_THRESHOLD
from dataclasses import dataclass
from src.config import STANDARD_FAMILIES

def compute_field_specific_experience(jd_job_title: str, work_experience: list) -> float:
    if not work_experience:
        return 0.0
    target_vec = embed_query(jd_job_title)
    total = 0.0
    for entry in work_experience:
        # Support both dictionary and dot-notation objects:
        title = entry["title"] if isinstance(entry, dict) else entry.title
        duration = entry["duration_years"] if isinstance(entry, dict) else entry.duration_years
        
        title_vec = embed_documents([title])[0]
        similarity = sum(x * y for x, y in zip(target_vec, title_vec))
        if similarity >= FIELD_MATCH_THRESHOLD:
            total += duration
    return total


EPS = 1e-6  # ten jobs of 0.1 year add up to 0.9999999999999999, not 1.0


@dataclass(frozen=True)
class EligibilityResult:
    passed: bool
    status: str | None    # "verified", "unverified", or None when the candidate fails
    rule: str             # "graduation_year", "no_minimum", "total_years" or "family"
    sure_years: float     # years in jobs labeled with the JD's family
    unsure_years: float   # years in jobs we are not sure about: no label (None), "cannot tell" ([]) or ["other"]
    total_years: float


def evaluate_eligibility(resume, jd, work_experience) -> EligibilityResult:
    total = sum((w.duration_years or 0.0) for w in work_experience)

    # Graduation year: unchanged.
    if jd.eligible_graduation_years and resume.graduation_year not in jd.eligible_graduation_years:
        return EligibilityResult(False, None, "graduation_year", 0.0, 0.0, total)

    # No minimum: everyone passes.
    minimum = jd.min_years_experience
    if not minimum:
        return EligibilityResult(True, "verified", "no_minimum", 0.0, 0.0, total)

    # The JD has no usable family: use total years, exactly like before.
    family = jd.family
    if family is None or family == "other" or family not in STANDARD_FAMILIES:
        passed = total + EPS >= minimum
        return EligibilityResult(passed, "unverified" if passed else None, "total_years", 0.0, total, total)

    # The family rule. w.families is read strictly: a missing attribute is a wiring bug and must fail loudly.
    sure = unsure = 0.0
    for w in work_experience:
        years = w.duration_years or 0.0
        real = [key for key in (w.families or []) if key != "other"]
        if not real:  # not sure: None (not labeled), [] (cannot tell) or ["other"] (not a real family)
            unsure += years
        elif family in real:
            sure += years

    if sure + EPS >= minimum:
        status = "verified"
    elif sure + unsure + EPS >= minimum:
        status = "unverified"
    else:
        status = None
    return EligibilityResult(status is not None, status, "family", sure, unsure, total)


def check_eligibility(resume, jd_requirements, work_experience) -> bool:
    """Old name, old answer (True or False). Callers keep working."""
    return evaluate_eligibility(resume, jd_requirements, work_experience).passed


def filter_eligible(resume_ids, resumes, work_by_id, jd):
    """Run the gate on every retrieved candidate. This runs BEFORE the cross-encoder.

    Returns (eligible_ids, results). eligible_ids keeps the input order and the input id objects.
    results has an EligibilityResult for every id that was checked.
    Ids are matched as strings, so a UUID and its text form find each other.
    An id with no resume row is skipped. A resume with no jobs is checked with an empty list.
    """
    resumes = {str(key): value for key, value in resumes.items()}
    work_by_id = {str(key): value for key, value in work_by_id.items()}
    eligible, results = [], {}
    for resume_id in resume_ids:
        resume = resumes.get(str(resume_id))
        if resume is None:
            continue
        result = evaluate_eligibility(resume, jd, work_by_id.get(str(resume_id), []))
        results[resume_id] = result
        if result.passed:
            eligible.append(resume_id)
    return eligible, results


def funnel_counts(results) -> dict:
    """Counts only, for the log. No names, no ids."""
    values = list(results.values())
    return {
        "checked": len(values),
        "passed": sum(r.passed for r in values),
        "verified": sum(r.status == "verified" for r in values),
        "unverified": sum(r.status == "unverified" for r in values),
        "rejected": sum(not r.passed for r in values),
    }
    
