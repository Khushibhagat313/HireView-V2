"""Label jobs that have no family labels yet.

  uv run python -m scripts.backfill_work_families --company-id <id> --dry-run --limit 5
  uv run python -m scripts.backfill_work_families --company-id <id>

Safe to run again. It only touches jobs whose families is NULL
(and, with --include-empty, jobs the labeler could not tell: []).
A job the labeler fails on stays NULL, so the next run tries it again.
"""
import argparse
from collections import Counter, defaultdict

from groq import RateLimitError

from src.agents.backoff import call_with_backoff
from src.agents.family_labeler import label_job_families
from src.db.store import get_unlabeled_work_experiences, update_work_experience_families


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--company-id", required=True)
    parser.add_argument("--dry-run", action="store_true", help="print the labels, write nothing")
    parser.add_argument("--limit", type=int, default=0, help="only the first N resumes (0 means all)")
    parser.add_argument("--include-empty", action="store_true", help="also redo jobs labeled []")
    args = parser.parse_args()

    rows = get_unlabeled_work_experiences(args.company_id, include_empty=args.include_empty)
    by_resume = defaultdict(list)
    for row in rows:
        by_resume[row.resume_id].append(row)
    resume_ids = list(by_resume)
    if args.limit:
        resume_ids = resume_ids[: args.limit]

    counts = Counter()
    for number, resume_id in enumerate(resume_ids, start=1):
        jobs = by_resume[resume_id]
        labels = call_with_backoff(label_job_families, jobs, retry_on=(RateLimitError,))
        for job, families in zip(jobs, labels):
            if families is None:
                counts["failed (stays NULL)"] += 1
            elif families == []:
                counts["cannot tell []"] += 1
            elif families == ["other"]:
                counts["other"] += 1
            elif len(families) == 1:
                counts["one family"] += 1
            else:
                counts["two families"] += 1
            if args.dry_run:
                print(f"{(job.title or '-')[:40]:40} | {(job.company_name or '-')[:26]:26} -> {families}")
            elif families is not None:
                update_work_experience_families(args.company_id, job.id, families)
        print(f"resume {number}/{len(resume_ids)} done")

    jobs_total = sum(counts.values())
    print()
    print(f"resumes: {len(resume_ids)}   jobs: {jobs_total}   {'(dry run, nothing written)' if args.dry_run else ''}")
    for name, count in counts.most_common():
        print(f"  {name:22} {count:>5}  {count / max(jobs_total, 1):6.1%}")


if __name__ == "__main__":
    main()