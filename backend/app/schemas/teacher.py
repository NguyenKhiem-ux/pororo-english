from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.account import AccountProfileResponse
from app.schemas.scheduling import Shift
from app.schemas.student import StudentClass


class TeacherProfileResponse(AccountProfileResponse):
    role: Literal["teacher"]


class TeacherClass(StudentClass):
    study_pattern: Literal["246", "357"]
    shift_code: Shift


class BlockingClass(BaseModel):
    id: UUID
    name: str
    status: Literal["pending", "ongoing"]


class BlockingSession(BaseModel):
    id: UUID
    class_name: str
    session_date: date
    shift_code: Shift
    status: Literal["scheduled", "completed"]


class TeacherLockBlockers(BaseModel):
    class_count: int
    session_count: int
    classes: list[BlockingClass] = Field(default_factory=list)
    sessions: list[BlockingSession] = Field(default_factory=list)


class TeacherResponse(TeacherProfileResponse):
    current_classes: list[TeacherClass]
    current_class_count: int
    has_assignments: bool
    lock_allowed: bool
    lock_blockers: TeacherLockBlockers


class TeacherListResponse(BaseModel):
    items: list[TeacherResponse]
    total: int


class TeacherHistoryItem(BaseModel):
    id: UUID
    class_id: UUID
    class_name: str
    course_name: str
    class_status: Literal["pending", "ongoing", "completed", "cancelled"]
    study_pattern: Literal["246", "357"]
    shift_code: Shift
    status: Literal["active", "cancelled"]
    created_at: datetime
    cancelled_at: datetime | None


class TeacherHistoryResponse(BaseModel):
    items: list[TeacherHistoryItem]
    total: int
