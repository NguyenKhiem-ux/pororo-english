from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.english_class import ClassResponse


class TeacherOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: EmailStr


class TeacherListResponse(BaseModel):
    items: list[TeacherOption]
    total: int


class AssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    teacher_id: UUID


class AssignmentCreate(AssignmentUpdate):
    class_id: UUID


class AssignmentResponse(AssignmentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    teacher_name: str
    teacher_email: EmailStr
    class_name: str
    study_pattern: str
    shift_code: str
    status: Literal["active", "cancelled"]
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None


class AssignmentListResponse(BaseModel):
    items: list[AssignmentResponse]
    total: int


class AssignmentClassResponse(ClassResponse):
    assignment: AssignmentResponse | None
    has_scheduled_sessions: bool


class AssignmentStats(BaseModel):
    assigned: int
    unassigned: int
    total: int


class AssignmentClassListResponse(BaseModel):
    items: list[AssignmentClassResponse]
    total: int
    stats: AssignmentStats
