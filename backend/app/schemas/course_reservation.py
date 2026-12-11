from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

ReservationStatus = Literal["pending", "active", "rejected", "resumed", "closed"]


class ReservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enrollment_id: UUID
    reason: str = Field(min_length=1, max_length=500)


class ReservationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=500)


class ReservationClosure(ReservationDecision):
    refund_required: bool = Field(strict=True)
    refund_completed: bool = Field(strict=True)

    @model_validator(mode="after")
    def require_handled_refund(self) -> Self:
        if self.refund_required and not self.refund_completed:
            raise ValueError("Cần hoàn tất xử lý hoàn tiền bên ngoài hệ thống trước khi kết thúc bảo lưu")
        return self


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    student_id: UUID
    student_name: str
    student_email: str
    student_phone: str | None
    course_id: UUID
    course_name: str
    request_id: UUID
    original_enrollment_id: UUID
    original_class_id: UUID
    original_class_name: str
    new_enrollment_id: UUID | None
    status: ReservationStatus
    reason: str
    completed_sessions_at_request: int
    created_at: datetime
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    resumed_by: UUID | None
    resumed_at: datetime | None
    closed_by: UUID | None
    closed_at: datetime | None
    closure_reason: str | None
    refund_required: bool | None
    refund_completed: bool | None


class ReservationList(BaseModel):
    items: list[ReservationResponse]
    total: int


class ReservationOption(BaseModel):
    enrollment_id: UUID
    class_id: UUID
    class_name: str
    course_name: str
    completed_sessions: int
    can_request: bool
    blockers: list[str]


class StudentReservations(ReservationList):
    options: list[ReservationOption]
