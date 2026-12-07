"""Add a `family` key to every frozen JD parse. It adds one key and changes nothing else.

  uv run python -m eval.enrich_jd_families           (skips parses that already have a family)
  uv run python -m eval.enrich_jd_families --force   (redo all)
"""
import argparse
import json
from pathlib import Path

from groq import RateLimitError

from src.agents.backoff import call_with_backoff
from src.agents.family_labeler import label_jd_family

PARSES = Path("eval/data/parsed_jds.json")
QUERIES = Path("eval/queries.jsonl")


def indent_of(text: str):
    """The indent the file already uses, so the rewrite does not reformat every line."""
    for line in text.splitlines()[1:]:
        stripped = line.lstrip(" ")
        if stripped:
            return len(line) - len(stripped) or 2
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    raw = PARSES.read_text(encoding="utf-8")
    parses = json.loads(raw)
    before = json.loads(raw)  # a second copy, for the safety check at the end

    texts, categories = {}, {}
    for line in QUERIES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            texts[row["query_id"]] = row["jd_text"]
            categories[row["query_id"]] = row["category"]

    for entry in parses.values():
        if entry["jd"].get("family") and not args.force:
            continue
        family = call_with_backoff(label_jd_family, texts[entry["query_id"]], retry_on=(RateLimitError,))
        entry["jd"]["family"] = family
        print(f"{categories[entry['query_id']]:26} -> {str(family):26} {entry['query_id']}")

    # Safety check: the only difference allowed is the family key.
    for key, entry in parses.items():
        old = {k: v for k, v in before[key]["jd"].items() if k != "family"}
        new = {k: v for k, v in entry["jd"].items() if k != "family"}
        assert old == new, f"unexpected change in {entry['query_id']}"
        assert entry["query_id"] == before[key]["query_id"]

    missing = [entry["query_id"] for entry in parses.values() if not entry["jd"].get("family")]
    PARSES.write_text(json.dumps(parses, indent=indent_of(raw), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{len(parses)} parses, {len(parses) - len(missing)} with a family. Without one: {missing or 'none'}")


if __name__ == "__main__":
    main()