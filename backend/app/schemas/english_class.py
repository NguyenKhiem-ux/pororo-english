from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


ClassStatus = Literal["pending", "ongoing", "completed", "cancelled"]
StudyPattern = Literal["246", "357"]
ShiftCode = Literal["evening_1", "evening_2"]


class ClassFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150)
    course_id: UUID
    min_students: int = Field(strict=True, gt=0, le=2147483647)
    max_students: int = Field(strict=True, gt=0, le=2147483647)
    study_pattern: StudyPattern
    shift_code: ShiftCode
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_capacity(self) -> Self:
        if self.max_students < self.min_students:
            raise ValueError("Si so toi da phai lon hon hoac bang si so toi thieu")
        if self.start_date is not None and self.end_date is not None and self.start_date > self.end_date:
            raise ValueError("Ngay ket thuc phai tu ngay bat dau tro di")
        return self


class ClassCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    study_pattern: StudyPattern
    shift_code: ShiftCode
    start_date: date | None = None
    end_date: date | None = None
    status: Literal["pending"] = "pending"

    @model_validator(mode="after")
    def validate_dates_together(self) -> Self:
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError("Ngay bat dau va ket thuc phai duoc cung cap cung nhau")
        if self.start_date is not None and self.start_date > self.end_date:
            raise ValueError("Ngày kết thúc không được trước ngày bắt đầu")
        return self


class ClassCreationCourse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str | None
    default_min_students: int | None
    default_max_students: int | None
    status: Literal["active", "inactive"]


class ClassCreationCourseList(BaseModel):
    items: list[ClassCreationCourse]
    total: int


class ClassUpdate(ClassFields):
    status: ClassStatus


class SessionTargetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total_sessions: int = Field(strict=True, gt=0, le=2147483647)


class ClassResponse(ClassUpdate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    course_name: str
    total_sessions_snapshot: int | None
    completed_by: UUID | None
    completed_at: datetime | None
    cancelled_by: UUID | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime


class ClassListItem(ClassResponse):
    active_students: int = Field(ge=0)


class ClassListResponse(BaseModel):
    items: list[ClassListItem]
    total: int


class ClassCancellation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=500)


class ClassCancellationCheck(BaseModel):
    class_id: UUID
    class_name: str
    active_students: int
    affected_requests: int
    course_active: bool
    can_cancel: bool
    blockers: list[str]


class ClassStartCheck(BaseModel):
    class_id: UUID
    opening_date: date
    teaching_start_date: date | None
    expected_end_date: date | None
    active_students: int
    min_students: int
    teacher_id: UUID | None
    teacher_name: str | None
    can_start: bool
    blockers: list[str]
