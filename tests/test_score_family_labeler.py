import json
from pathlib import Path

from eval.score_family_labeler import format_report, is_correct, score_rows

ROWS = json.loads((Path(__file__).parent / "data" / "family_gold.json").read_text(encoding="utf-8"))


def test_a_perfect_labeler_passes_every_bar():
    report = score_rows(ROWS, [row["expected"] for row in ROWS])
    assert report["passed"] is True
    assert report["failures"] == 0 and report["misses"] == []
    assert "RESULT: PASS" in format_report(report)


def test_a_labeler_that_always_fails_does_not_pass():
    report = score_rows(ROWS, [None] * len(ROWS))
    assert report["passed"] is False
    assert report["failures"] == len(ROWS)
    assert "RESULT: FAIL" in format_report(report)


def test_a_labeler_that_says_other_for_everything_does_not_pass():
    assert score_rows(ROWS, [["other"]] * len(ROWS))["passed"] is False


def test_clear_rows_need_the_main_family_first():
    row = {"kind": "clear", "expected": ["technology"]}
    assert is_correct(row, ["technology"])
    assert is_correct(row, ["technology", "finance_accounting"])
    assert not is_correct(row, ["finance_accounting", "technology"])
    assert not is_correct(row, [])
    assert not is_correct(row, None)


def test_hybrid_rows_need_both_families_in_any_order():
    row = {"kind": "hybrid", "expected": ["technology", "finance_accounting"]}
    assert is_correct(row, ["finance_accounting", "technology"])
    assert not is_correct(row, ["technology"])


def test_vague_rows_accept_cannot_tell_but_not_a_wrong_family():
    row = {"kind": "vague", "expected": ["finance_accounting"], "also_ok": [[]]}
    assert is_correct(row, ["finance_accounting"]) and is_correct(row, [])
    assert not is_correct(row, ["technology"])


def test_confident_wrong_answers_on_vague_rows_are_counted():
    predictions = [row["expected"] for row in ROWS]
    vague = [i for i, row in enumerate(ROWS) if row["kind"] == "vague"]
    for i in vague[:2]:
        predictions[i] = ["technology"]
    report = score_rows(ROWS, predictions)
    assert report["vague_wrong"] == 2
    assert report["checks"]["vague_wrong"] is False