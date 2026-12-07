"""List every benchmark candidate whose gate result changes when the family rule replaces total years.

  uv run python -m eval.review_gate_changes

Before any resume is labeled it must report 0 changes.
"""
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from src.db.store import get_resumes, get_work_experiences_many
from src.schemas.job import JDRequirements
from src.scoring.eligibility import evaluate_eligibility

DATA = Path("eval/data")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    id_map = read_json(DATA / "cand_id_map.json")
    company_id = id_map["company_id"]
    cand_of = {str(resume_id): cand for cand, resume_id in id_map["resumes"].items()}
    resume_ids = list(id_map["resumes"].values())

    resumes = {str(k): v for k, v in get_resumes(company_id, resume_ids).items()}
    jobs = {
        str(k): [SimpleNamespace(title=w.title, duration_years=w.duration_years, families=w.families) for w in rows]
        for k, rows in get_work_experiences_many(company_id, resume_ids).items()
    }

    queries = {}
    for line in Path("eval/queries.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            queries[row["query_id"]] = row

    flips, per_query = [], {}
    for entry in read_json(DATA / "parsed_jds.json").values():
        query_id = entry["query_id"]
        jd_family = JDRequirements(**entry["jd"])
        jd_total = jd_family.model_copy(update={"family": None})  # the old rule: total years
        grades = queries[query_id]["ground_truth"]
        tally = Counter()
        for resume_id, cand in cand_of.items():
            work = jobs.get(resume_id, [])
            old = evaluate_eligibility(resumes[resume_id], jd_total, work)
            new = evaluate_eligibility(resumes[resume_id], jd_family, work)
            tally[new.status or "rejected"] += 1
            if old.passed != new.passed:
                flips.append((grades.get(cand, 0), query_id, cand, jd_family, new, work))
        per_query[query_id] = tally

    flips.sort(key=lambda f: (-f[0], f[1], f[2]))
    for grade, query_id, cand, jd, result, work in flips:
        jobs_text = "; ".join(f"{w.title} {w.families} {w.duration_years}y" for w in work)
        print(f"grade {grade}  {query_id}  {cand}  JD {jd.family}, needs {jd.min_years_experience}y")
        print(f"    sure {result.sure_years} | unsure {result.unsure_years} | total {result.total_years}  -> rejected")
        print(f"    jobs: {jobs_text}")

    relevant = sum(1 for f in flips if f[0] >= 1)
    print(f"\nchanged decisions: {len(flips)}   of those, relevant candidates (grade 1 or more): {relevant}")
    print("These only ever go from pass to fail. Judge every relevant one.")
    print("\nper query: verified / unverified / rejected")
    for query_id, tally in per_query.items():
        print(f"  {query_id:42} {tally['verified']:>3} / {tally['unverified']:>3} / {tally['rejected']:>3}")


if __name__ == "__main__":
    main()