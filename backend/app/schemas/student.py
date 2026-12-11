from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from app.schemas.account import AccountProfileResponse, AccountProfileUpdate


class StudentProfileUpdate(AccountProfileUpdate):
    pass


class StudentProfileResponse(AccountProfileResponse):
    role: Literal["student"]


class StudentClass(BaseModel):
    id: UUID
    name: str
    course_name: str
    status: Literal["pending", "ongoing"]


class StudentResponse(StudentProfileResponse):
    current_classes: list[StudentClass]
    current_class_count: int
    has_enrollments: bool


class StudentListResponse(BaseModel):
    items: list[StudentResponse]
    total: int


class StudentEnrollment(BaseModel):
    id: UUID
    class_id: UUID
    class_name: str
    course_name: str
    class_status: Literal["pending", "ongoing", "completed", "cancelled"]
    status: Literal["active", "cancelled"]
    enrolled_at: datetime
    cancelled_at: datetime | None


class StudentEnrollmentListResponse(BaseModel):
    items: list[StudentEnrollment]
    total: int
