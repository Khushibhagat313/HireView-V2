import random
import uuid
from types import SimpleNamespace as NS

import pytest

from src.config import STANDARD_FAMILIES
from src.scoring.eligibility import (
    check_eligibility,
    evaluate_eligibility,
    filter_eligible,
    funnel_counts,
)

PERSON = NS(graduation_year=2020)


def job(families, years):
    return NS(title="x", duration_years=years, families=families)


def jd(family, minimum=3.0, grad_years=None):
    return NS(family=family, min_years_experience=minimum, eligible_graduation_years=grad_years or [])


# ---- the family rule ----
def test_career_switcher_fails():
    work = [job(["sales_bizdev"], 5.0), job(["technology"], 0.5)]
    result = evaluate_eligibility(PERSON, jd("technology"), work)
    assert not result.passed
    assert result.status is None
    assert (result.sure_years, result.unsure_years, result.total_years) == (0.5, 0.0, 5.5)


def test_enough_years_in_the_family_is_verified():
    result = evaluate_eligibility(PERSON, jd("technology"), [job(["technology"], 4.0)])
    assert result.passed and result.status == "verified" and result.rule == "family"
    assert result.sure_years == 4.0


def test_hybrid_job_counts_for_both_families():
    work = [job(["finance_accounting", "technology"], 3.0)]
    for family in ("technology", "finance_accounting"):
        result = evaluate_eligibility(PERSON, jd(family), work)
        assert result.passed and result.status == "verified"
    assert not evaluate_eligibility(PERSON, jd("sales_bizdev"), work).passed


@pytest.mark.parametrize("unlabeled", [None, []])
def test_unlabeled_job_is_unsure_not_rejected(unlabeled):
    result = evaluate_eligibility(PERSON, jd("technology"), [job(unlabeled, 4.0)])
    assert result.passed and result.status == "unverified"
    assert (result.sure_years, result.unsure_years) == (0.0, 4.0)


def test_sure_plus_unsure_years_can_reach_the_minimum():
    work = [job(["technology"], 2.0), job(None, 1.5)]
    result = evaluate_eligibility(PERSON, jd("technology"), work)
    assert result.passed and result.status == "unverified"
    assert (result.sure_years, result.unsure_years) == (2.0, 1.5)


def test_sure_plus_unsure_still_too_short_fails():
    work = [job(["technology"], 1.0), job(None, 1.0), job(["sales_bizdev"], 10.0)]
    assert not evaluate_eligibility(PERSON, jd("technology"), work).passed


def test_jobs_labeled_other_count_as_unsure():
    # "other" is not a real family. The labeler was not sure, so the years count and nobody is rejected by a guess.
    result = evaluate_eligibility(PERSON, jd("technology"), [job(["other"], 4.0)])
    assert result.passed and result.status == "unverified"
    assert (result.sure_years, result.unsure_years) == (0.0, 4.0)
    # A job in another real family still counts for nothing.
    work = [job(["technology"], 2.0), job(["other"], 1.5), job(["sales_bizdev"], 10.0)]
    result = evaluate_eligibility(PERSON, jd("technology", minimum=5.0), work)
    assert not result.passed  # 2 sure + 1.5 unsure = 3.5, and the 10 sales years count for nothing
    assert (result.sure_years, result.unsure_years) == (2.0, 1.5)
    assert evaluate_eligibility(PERSON, jd("technology", minimum=5.0), work + [job(None, 1.5)]).passed  # 2 + 3 = 5
    # A stray "other" next to a real family does not hide the real family.
    assert evaluate_eligibility(PERSON, jd("technology"), [job(["other", "technology"], 4.0)]).status == "verified"


def test_a_candidate_with_no_jobs_fails_when_there_is_a_minimum():
    assert not evaluate_eligibility(PERSON, jd("technology"), []).passed


# ---- the fallbacks ----
@pytest.mark.parametrize("family", ["other", None, "banana"])
def test_jd_without_a_usable_family_uses_total_years(family):
    work = [job(["sales_bizdev"], 5.0)]
    result = evaluate_eligibility(PERSON, jd(family), work)
    assert result.passed and result.rule == "total_years" and result.status == "unverified"
    assert not evaluate_eligibility(PERSON, jd(family, minimum=6.0), work).passed


@pytest.mark.parametrize("minimum", [None, 0, 0.0])
def test_no_minimum_always_passes(minimum):
    result = evaluate_eligibility(PERSON, jd("technology", minimum=minimum), [])
    assert result.passed and result.status == "verified" and result.rule == "no_minimum"


def test_graduation_year_is_still_checked():
    work = [job(["technology"], 5.0)]
    assert not evaluate_eligibility(NS(graduation_year=2020), jd("technology", grad_years=[2022]), work).passed
    assert evaluate_eligibility(NS(graduation_year=2022), jd("technology", grad_years=[2022]), work).passed
    result = evaluate_eligibility(NS(graduation_year=None), jd("technology", grad_years=[2022]), work)
    assert not result.passed and result.rule == "graduation_year"


# ---- numbers and strictness ----
def test_ten_jobs_of_a_tenth_of_a_year_reach_one_year():
    work = [job(["technology"], 0.1) for _ in range(10)]
    one_by_one = 0.0
    for w in work:
        one_by_one += w.duration_years
    assert one_by_one < 1.0  # the float trap is real: this is 0.9999999999999999
    result = evaluate_eligibility(PERSON, jd("technology", minimum=1.0), work)
    assert result.passed and result.status == "verified"


def test_missing_duration_counts_as_zero():
    result = evaluate_eligibility(PERSON, jd("technology"), [job(["technology"], None)])
    assert result.total_years == 0.0 and not result.passed


def test_missing_attributes_are_loud_errors():
    with pytest.raises(AttributeError):
        evaluate_eligibility(PERSON, jd("technology"), [NS(title="x", duration_years=1.0)])  # no families
    with pytest.raises(AttributeError):
        evaluate_eligibility(PERSON, NS(min_years_experience=3.0, eligible_graduation_years=[]), [])  # no family


def test_check_eligibility_still_returns_a_bool():
    assert check_eligibility(PERSON, jd("technology"), [job(["technology"], 4.0)]) is True
    assert check_eligibility(PERSON, jd("technology"), [job(["sales_bizdev"], 4.0)]) is False


# ---- rules that must always hold ----
LABELS = [None, [], ["other"], ["technology"], ["sales_bizdev"], ["finance_accounting", "technology"], ["technology", "legal_compliance"]]
YEARS = [0.0, 0.25, 0.5, 1.0, 2.0, 3.5, 6.0]


def random_work(rng):
    return [job(rng.choice(LABELS), rng.choice(YEARS)) for _ in range(rng.randint(0, 6))]


def test_sure_plus_unsure_never_exceeds_total():
    rng = random.Random(1)
    for _ in range(500):
        result = evaluate_eligibility(PERSON, jd(rng.choice(STANDARD_FAMILIES), rng.choice([1.0, 3.0, 5.0])), random_work(rng))
        assert result.sure_years + result.unsure_years <= result.total_years + 1e-9


def test_the_family_rule_never_admits_more_than_total_years():
    rng = random.Random(2)
    for _ in range(500):
        work = random_work(rng)
        minimum = rng.choice([1.0, 3.0, 5.0])
        with_family = evaluate_eligibility(PERSON, jd(rng.choice(STANDARD_FAMILIES), minimum), work)
        total_only = evaluate_eligibility(PERSON, jd(None, minimum), work)
        if with_family.passed:
            assert total_only.passed


# ---- filter_eligible and funnel_counts ----
def test_filter_eligible_keeps_order_and_reports_every_candidate():
    resumes = {"a": PERSON, "b": PERSON, "c": PERSON}
    work = {"a": [job(["technology"], 4.0)], "b": [job(["sales_bizdev"], 4.0)], "c": [job(None, 4.0)]}
    eligible, results = filter_eligible(["c", "b", "a"], resumes, work, jd("technology"))
    assert eligible == ["c", "a"]
    assert set(results) == {"a", "b", "c"}
    assert results["a"].status == "verified"
    assert results["c"].status == "unverified"
    assert results["b"].status is None


def test_filter_eligible_skips_an_id_without_a_resume():
    eligible, results = filter_eligible(["a", "ghost"], {"a": PERSON}, {"a": [job(["technology"], 4.0)]}, jd("technology"))
    assert eligible == ["a"] and set(results) == {"a"}


def test_filter_eligible_handles_nobody_retrieved_and_nobody_passing():
    assert filter_eligible([], {}, {}, jd("technology")) == ([], {})
    eligible, results = filter_eligible(["a"], {"a": PERSON}, {}, jd("technology"))
    assert eligible == [] and not results["a"].passed


def test_filter_eligible_matches_ids_even_when_the_key_types_differ():
    rid = uuid.UUID(int=7)
    work = [job(["technology"], 4.0)]
    eligible, results = filter_eligible([rid], {str(rid): PERSON}, {str(rid): work}, jd("technology"))
    assert eligible == [rid] and results[rid].passed
    eligible, _ = filter_eligible([str(rid)], {rid: PERSON}, {rid: work}, jd("technology"))
    assert eligible == [str(rid)]


def test_funnel_counts():
    resumes = {key: PERSON for key in "abc"}
    work = {"a": [job(["technology"], 4.0)], "b": [job(None, 4.0)], "c": []}
    _, results = filter_eligible(["a", "b", "c"], resumes, work, jd("technology"))
    assert funnel_counts(results) == {"checked": 3, "passed": 2, "verified": 1, "unverified": 1, "rejected": 1}