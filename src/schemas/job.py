from pydantic import BaseModel, field_validator
from src.families import clean_family

class JDRequirements(BaseModel):
    job_title: str
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    responsibilities: list[str] = []
    min_years_experience: float | None = None
    education_requirement: str | None = None
    eligible_graduation_years: list[int] = []
    hyde_text: str

    family: str | None = None

    @field_validator("family", mode="before")
    @classmethod
    def _clean_family(cls, value):
        return clean_family(value)

