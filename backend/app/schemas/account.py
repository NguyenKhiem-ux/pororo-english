from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.auth import RegisterRequest


class AccountProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(max_length=20)

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return RegisterRequest.normalize_name(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        return value or None


class AccountProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: EmailStr
    phone: str | None
    role: Literal["student", "teacher", "consultant"]
    status: Literal["active", "inactive"]
    created_at: datetime
