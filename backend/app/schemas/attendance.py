from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


AttendanceStatus = Literal["present", "absent", "excused"]

from app.schemas.registration import EnrollmentDropoutState


class AttendanceMark(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: AttendanceStatus
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def empty_note_is_none(cls, value: str | None):
        return value or None


class AttendanceBatchItem(AttendanceMark):
    student_id: UUID


class AttendanceBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[AttendanceBatchItem] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def unique_students(self) -> Self:
        ids = [item.student_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Moi hoc vien chi duoc xuat hien mot lan")
        return self


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    session_id: UUID
    class_id: UUID
    class_name: str
    session_date: date
    student_id: UUID
    student_name: str
    student_email: EmailStr
    status: AttendanceStatus
    note: str | None
    marked_by: UUID
    marker_name: str
    marked_at: datetime
    updated_at: datetime


class AttendanceListResponse(BaseModel):
    items: list[AttendanceResponse]
    total: int


class AttendanceBatchResponse(AttendanceListResponse):
    pass


class AttendanceRosterItem(EnrollmentDropoutState):
    model_config = ConfigDict(from_attributes=True)
    enrollment_id: UUID
    student_id: UUID
    student_name: str
    student_email: EmailStr
    enrolled_at: datetime
    cancelled_at: datetime | None
    attendance: AttendanceResponse | None


class AttendanceRosterResponse(BaseModel):
    items: list[AttendanceRosterItem]
    total: int
    can_mark: bool = False
    mark_block_reason: str | None = None
    can_confirm: bool = False
    confirm_block_reason: str | None = None


class AttendanceStatistics(BaseModel):
    present: int
    absent: int
    excused: int
    total_marked: int
    attendance_rate: float = Field(ge=0, le=100)
