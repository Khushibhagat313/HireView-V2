from src.db.models import WorkExperience


def test_families_column_is_nullable_and_none_is_stored_as_sql_null():
    column = WorkExperience.__table__.c.families
    assert column.nullable is True
    assert column.type.none_as_null is True