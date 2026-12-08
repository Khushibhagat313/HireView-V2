"""Score the family labeler on the hand-made gold set. Uses the live LLM.

Run:  uv run python -m eval.score_family_labeler
Exit code 0 when every bar is met, 1 when one is missed.
"""
import json
import random
from pathlib import Path
from types import SimpleNamespace

GOLD = Path("tests/data/family_gold.json")
KINDS = ("clear", "hybrid", "vague", "edge")
CHUNK = 6  # jobs per LLM call, about the size of a real resume
BARS = {
    "clear": 0.90,           # the main family is right
    "hybrid": 0.70,          # both families right, in any order
    "hybrid_overlap": 0.90,  # at least one of the two families is right
    "edge": 0.75,
    "vague_wrong": 1,        # at most this many confident wrong answers on vague titles
    "other_rate": 0.10,      # share of answers that are exactly ["other"] (must stay below)
    "failure_rate": 0.05,    # share of jobs the labeler could not label at all (must stay below)
}


def is_correct(row, predicted) -> bool:
    if predicted is None:
        return False
    expected = row["expected"]
    if row["kind"] == "clear":
        return bool(predicted) and predicted[0] == expected[0]
    if row["kind"] == "hybrid":
        return set(predicted) == set(expected)
    return predicted in [expected] + row.get("also_ok", [])


def score_rows(rows, predictions) -> dict:
    kinds = {kind: {"n": 0, "ok": 0} for kind in KINDS}
    overlap = vague_wrong = failures = other = 0
    misses = []
    for row, predicted in zip(rows, predictions):
        kind = row["kind"]
        ok = is_correct(row, predicted)
        kinds[kind]["n"] += 1
        kinds[kind]["ok"] += ok
        if predicted is None:
            failures += 1
        elif predicted == ["other"]:
            other += 1
        if kind == "hybrid" and predicted and set(predicted) & set(row["expected"]):
            overlap += 1
        if kind == "vague" and predicted and not ok:
            vague_wrong += 1
        if not ok:
            misses.append(
                {"kind": kind, "title": row["title"], "company": row["company"], "expected": row["expected"], "got": predicted}
            )

    def rate(kind):
        return kinds[kind]["ok"] / kinds[kind]["n"] if kinds[kind]["n"] else 1.0

    total = len(rows)
    hybrid_n = kinds["hybrid"]["n"]
    checks = {
        "clear": rate("clear") >= BARS["clear"],
        "hybrid": rate("hybrid") >= BARS["hybrid"],
        "hybrid_overlap": (overlap / hybrid_n if hybrid_n else 1.0) >= BARS["hybrid_overlap"],
        "edge": rate("edge") >= BARS["edge"],
        "vague_wrong": vague_wrong <= BARS["vague_wrong"],
        "other_rate": other / total < BARS["other_rate"],
        "failure_rate": failures / total < BARS["failure_rate"],
    }
    return {
        "kinds": kinds,
        "overlap": overlap,
        "vague_wrong": vague_wrong,
        "failures": failures,
        "other": other,
        "total": total,
        "misses": misses,
        "checks": checks,
        "passed": all(checks.values()),
    }


def format_report(report) -> str:
    kinds, total = report["kinds"], report["total"]
    mark = lambda name: "ok " if report["checks"][name] else "LOW"

    def line(kind, name, bar):
        n, ok = kinds[kind]["n"], kinds[kind]["ok"]
        return f"[{mark(name)}] {kind:7} {ok:>3}/{n:<3} {ok / n:6.1%}   bar {bar}"

    lines = [
        line("clear", "clear", ">= 90%   (main family first)"),
        line("hybrid", "hybrid", ">= 70%   (both families, any order)"),
        f"[{mark('hybrid_overlap')}]         at least one right family: {report['overlap']}/{kinds['hybrid']['n']}   bar >= 90%",
        line("edge", "edge", ">= 75%"),
        f"[{mark('vague_wrong')}] vague   confident wrong answers: {report['vague_wrong']}   bar <= {BARS['vague_wrong']}",
        f"[{mark('other_rate')}] answers that are exactly ['other']: {report['other']}/{total} = {report['other'] / total:.1%}   bar < 10%",
        f"[{mark('failure_rate')}] jobs the labeler could not label: {report['failures']}/{total}   bar < 5%",
        "",
    ]
    if report["misses"]:
        lines.append("Every miss (read each one before you change anything):")
        for m in report["misses"]:
            lines.append(f"  [{m['kind']}] {m['title']} @ {m['company']}: expected {m['expected']}, got {m['got']}")
        lines.append("")
    lines.append("RESULT: PASS" if report["passed"] else "RESULT: FAIL")
    return "\n".join(lines)


def main() -> None:
    from groq import RateLimitError

    from src.agents.backoff import call_with_backoff
    from src.agents.family_labeler import label_job_families

    rows = json.loads(GOLD.read_text(encoding="utf-8"))
    order = list(range(len(rows)))
    random.Random(7).shuffle(order)  # mixed careers, the same mix every run
    predictions = [None] * len(rows)
    for start in range(0, len(order), CHUNK):
        chunk = order[start : start + CHUNK]
        entries = [SimpleNamespace(title=rows[i]["title"], company_name=rows[i]["company"]) for i in chunk]
        labels = call_with_backoff(label_job_families, entries, retry_on=(RateLimitError,))
        for i, label in zip(chunk, labels):
            predictions[i] = label
    report = score_rows(rows, predictions)
    print(format_report(report))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()