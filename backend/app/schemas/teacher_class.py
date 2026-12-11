from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.english_class import ClassStatus
from app.schemas.registration import EnrollmentDropoutState


class TeacherCourseOption(BaseModel):
    id: UUID
    name: str


class TeacherClassResponse(BaseModel):
    id: UUID
    name: str
    course_id: UUID
    course_name: str
    study_pattern: Literal["246", "357"]
    shift_code: Literal["evening_1", "evening_2"]
    status: ClassStatus
    start_date: date | None
    end_date: date | None
    active_students: int = Field(ge=0)
    required_sessions: int | None = Field(ge=1)
    confirmed_sessions: int = Field(ge=0)
    remaining_to_complete: int | None = Field(ge=0)


class TeacherClassListResponse(BaseModel):
    items: list[TeacherClassResponse]
    total: int
    courses: list[TeacherCourseOption]


class TeacherClassStudent(EnrollmentDropoutState):
    enrollment_id: UUID
    student_id: UUID
    student_name: str
    enrollment_status: Literal["active", "cancelled"]


class TeacherClassStudentList(BaseModel):
    items: list[TeacherClassStudent]
    total: int
    class_status: ClassStatus
    completed_sessions: int


class EnrollmentDropoutUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_dropped_out: bool = Field(strict=True)
