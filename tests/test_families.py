import re

import pytest

from src.config import FAMILY_DESCRIPTIONS, MAX_FAMILIES_PER_JOB, STANDARD_FAMILIES
from src.families import clean_families, clean_family


def test_sixteen_unique_keys_and_other_is_last():
    assert len(STANDARD_FAMILIES) == 16
    assert len(set(STANDARD_FAMILIES)) == 16
    assert STANDARD_FAMILIES[0] == "technology"
    assert STANDARD_FAMILIES[-1] == "other"


def test_keys_are_plain_lowercase_words():
    for key in STANDARD_FAMILIES:
        assert re.fullmatch(r"[a-z]+(_[a-z]+)*", key), key


def test_every_key_has_a_description():
    assert set(FAMILY_DESCRIPTIONS) == set(STANDARD_FAMILIES)
    assert all(text.strip() for text in FAMILY_DESCRIPTIONS.values())


def test_a_job_gets_at_most_two_families():
    assert MAX_FAMILIES_PER_JOB == 2


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, None),
        ("technology", ["technology"]),
        ("  Technology ", ["technology"]),
        (["technology"], ["technology"]),
        (["technology", "technology"], ["technology"]),
        (["technology", "banana"], ["technology"]),
        (["banana"], []),
        ([], []),
        (["technology", "sales_bizdev", "finance_accounting"], ["technology", "sales_bizdev"]),
        (["other", "technology"], ["technology"]),
        (["technology", "other"], ["technology"]),
        (["other"], ["other"]),
        (5, None),
        (4.5, None),
        (True, None),
        ({"a": 1}, None),
        ([1, None, "legal_compliance"], ["legal_compliance"]),
        (("technology", "legal_compliance"), ["technology", "legal_compliance"]),
    ],
)
def test_clean_families(value, expected):
    assert clean_families(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, None),
        ("technology", "technology"),
        (" Legal_Compliance ", "legal_compliance"),
        ("banana", None),
        (["banana", "hr_recruiting", "technology"], "hr_recruiting"),
        ([], None),
        (7, None),
        ({"family": "technology"}, None),
    ],
)
def test_clean_family(value, expected):
    assert clean_family(value) == expected