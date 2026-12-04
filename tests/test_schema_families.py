import json
from pathlib import Path

from src.schemas.job import JDRequirements
from src.schemas.resume import WorkExperienceEntry

PARSES = Path(__file__).resolve().parents[1] / "eval" / "data" / "parsed_jds.json"


def make_entry(**extra):
    return WorkExperienceEntry(title="Backend Developer", company_name="Northwind", duration_years=2.0, **extra)


def frozen_jds():
    return [entry["jd"] for entry in json.loads(PARSES.read_text(encoding="utf-8")).values()]


def jd_data(**extra):
    data = dict(frozen_jds()[0])
    data.pop("family", None)  # the frozen file gets a family in Step 6
    data.update(extra)
    return data


def test_old_entry_without_families_loads_as_none():
    assert make_entry().families is None


def test_entry_families_are_cleaned():
    assert make_entry(families="Technology").families == ["technology"]
    assert make_entry(families=["technology", "banana", "sales_bizdev", "legal_compliance"]).families == [
        "technology",
        "sales_bizdev",
    ]
    assert make_entry(families=["banana"]).families == []
    assert make_entry(families=[]).families == []
    assert make_entry(families=["other", "technology"]).families == ["technology"]


def test_entry_with_junk_families_never_raises():
    for junk in (123, {"a": 1}, [None, 5], 4.5, True):
        assert make_entry(families=junk).families in (None, [])


def test_entry_round_trips_through_json():
    entry = make_entry(families=["technology", "finance_accounting"])
    again = WorkExperienceEntry.model_validate_json(entry.model_dump_json())
    assert again.families == ["technology", "finance_accounting"]


def test_every_frozen_jd_parse_still_loads_with_no_family():
    for data in frozen_jds():
        data = {key: value for key, value in data.items() if key != "family"}
        assert JDRequirements(**data).family is None


def test_jd_family_is_cleaned():
    assert JDRequirements(**jd_data(family="Technology")).family == "technology"
    assert JDRequirements(**jd_data(family="banana")).family is None
    assert JDRequirements(**jd_data(family=None)).family is None
    assert JDRequirements(**jd_data(family=["x", "legal_compliance"])).family == "legal_compliance"
    assert JDRequirements(**jd_data(family=42)).family is None