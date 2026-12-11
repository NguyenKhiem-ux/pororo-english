
import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)


class RegisterRequest(BaseModel):
    """Du lieu nguoi dung gui khi dang ky."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(
        min_length=2,
        max_length=150,
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128,
    )

    phone: str | None = Field(
        default=None,
        max_length=20,
    )

    role: Literal[
        "student",
        "teacher",
        "consultant",
    ] = "student"

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        name = " ".join(value.split())

        if len(name) < 2:
            raise ValueError("Ho ten khong hop le")

        return name

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return str(value).lower()


class UserResponse(BaseModel):
    """Du lieu cong khai tra ve cho client."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str | None
    role: str
    status: str
    approved_by: uuid.UUID | None = None
    approved_at: datetime | None = None
    created_at: datetime

class LoginRequest(BaseModel):
    """Du lieu dang nhap."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def normalize_login_email(cls, value: str) -> str:
        return str(value).lower()


class TokenResponse(BaseModel):
    """Ket qua dang nhap thanh cong."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    session_id: uuid.UUID
    session_expires_at: datetime
