import json
from collections import Counter
from pathlib import Path

from src.config import STANDARD_FAMILIES
from src.families import clean_families

GOLD = Path(__file__).parent / "data" / "family_gold.json"
KINDS = {"clear", "hybrid", "vague", "edge"}


def rows():
    return json.loads(GOLD.read_text(encoding="utf-8"))


def test_enough_rows():
    assert len(rows()) >= 60


def test_every_row_is_well_formed():
    for row in rows():
        assert {"title", "company", "kind", "expected"} <= set(row)
        assert row["kind"] in KINDS
        assert clean_families(row["expected"]) == row["expected"], row
        for other_answer in row.get("also_ok", []):
            assert clean_families(other_answer) == other_answer, row


def test_clear_rows_have_one_family_and_hybrid_rows_have_two():
    for row in rows():
        if row["kind"] == "clear":
            assert len(row["expected"]) == 1 and row["expected"] != ["other"], row
        if row["kind"] == "hybrid":
            assert len(set(row["expected"])) == 2, row


def test_every_real_family_has_at_least_three_clear_rows():
    clear = Counter(row["expected"][0] for row in rows() if row["kind"] == "clear")
    for key in STANDARD_FAMILIES:
        if key != "other":
            assert clear[key] >= 3, key


def test_no_duplicate_rows():
    pairs = [(row["title"].lower(), row["company"].lower()) for row in rows()]
    assert len(pairs) == len(set(pairs))