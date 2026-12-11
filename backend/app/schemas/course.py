import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

CourseStatus = Literal["active", "inactive"]


class CourseFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150)
    code: str | None = Field(default=None, min_length=1, max_length=50, pattern=r"^[A-Z0-9_-]+$")
    default_min_students: int | None = Field(default=None, strict=True, gt=0, le=2147483647)
    default_max_students: int | None = Field(default=None, strict=True, gt=0, le=2147483647)
    program: str = Field(min_length=1, max_length=100)
    description: Annotated[str, StringConstraints(strict=True, strip_whitespace=False, max_length=1000)] | None = None
    duration_months: int = Field(strict=True, ge=1, le=120)
    standard_tuition: Decimal = Field(ge=0, max_digits=14, decimal_places=2, allow_inf_nan=False)
    status: CourseStatus = "active"

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        return "".join(value.split()).upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_capacity(self) -> Self:
        if self.default_min_students is not None and self.default_max_students is not None:
            if self.default_min_students > self.default_max_students:
                raise ValueError("Sĩ số tối thiểu mặc định không được vượt quá sĩ số tối đa")
        return self

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Description cannot contain null characters")
        return value if value is not None and value.strip() else None


class CourseInput(CourseFields):
    code: str = Field(min_length=1, max_length=50, pattern=r"^[A-Z0-9_-]+$")
    default_min_students: int = Field(strict=True, gt=0, le=2147483647)
    default_max_students: int = Field(strict=True, gt=0, le=2147483647)
    total_sessions: int = Field(strict=True, gt=0, le=2147483647)
    passing_score: Decimal = Field(ge=0, le=10, max_digits=4, decimal_places=2, allow_inf_nan=False)


class CourseUpdate(CourseInput):
    deactivation_reason: str | None = Field(default=None, min_length=1, max_length=500)
    code: str | None = Field(default=None, min_length=1, max_length=50, pattern=r"^[A-Z0-9_-]+$")
    default_min_students: int | None = Field(default=None, strict=True, gt=0, le=2147483647)
    default_max_students: int | None = Field(default=None, strict=True, gt=0, le=2147483647)

    @model_validator(mode="after")
    def preserve_configuration(self) -> Self:
        for field in ("code", "default_min_students", "default_max_students"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError("Không được xóa cấu hình khóa học; bỏ qua trường nếu muốn giữ nguyên")
        return self


class CourseResponse(CourseFields):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    total_sessions: int | None
    passing_score: Decimal | None
    created_at: datetime
    updated_at: datetime


class CourseListResponse(BaseModel):
    items: list[CourseResponse]
    total: int


class CourseDeactivation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=500)


class CourseDeactivationCheck(BaseModel):
    course_id: uuid.UUID
    waiting_requests: int
