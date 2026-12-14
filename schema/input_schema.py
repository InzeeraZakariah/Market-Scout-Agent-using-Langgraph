from typing import Optional, Literal
from pydantic import BaseModel, Field, field_validator

class HiringRequest(BaseModel):
    role: str = Field(min_length=2,max_length=100)
    location: str = Field(min_length=2,max_length=100)
    experience: Optional[str] = Field(default=None)
    work_mode: Optional[Literal["Remote","On-site","Hybrid","Any"]] = Field(default=None)
    employment_type: Optional[Literal["Full-time","Part-time","Internship", "Contract", "Apprenticeship", "Any"]] = Field(default="Any")
    currency: Optional[str] = Field(default="INR", min_length=3, max_length=3)
    date_range: Optional[Literal["Last 7 days", "Last 30 days", "Last 90 days"]] = Field(default="Last 30 days",)
    target_postings: int = Field(default=100, ge=10,le=500,)

    @field_validator("role", "location")
    @classmethod
    def clean_required_fields(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value

        value = value.strip().upper()
        if not value.isalpha():
            raise ValueError("Currency must contain alphabetic characters only.")
        return value

    @field_validator("experience")
    @classmethod
    def clean_experience(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        return value if value else None

    model_config = {
        "str_strip_whitespace": True,
        "extra": "forbid"
    }
