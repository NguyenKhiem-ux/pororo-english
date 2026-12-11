from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.attendance_statistics import AttendanceSummary
from app.schemas.english_class import ClassStatus
from app.schemas.learning_result import OutcomeStatus

from app.schemas.registration import EnrollmentDropoutState


class ProgressAttendance(BaseModel):
    total_sessions: int = Field(ge=0)
    marked_sessions: int = Field(ge=0)
    unmarked_sessions: int = Field(ge=0)
    present: int = Field(ge=0)
    absent: int = Field(ge=0)
    excused: int = Field(ge=0)
    attendance_rate: float = Field(ge=0, le=100)
    attendance_rate_denominator: int = Field(ge=0)


class ProgressResult(BaseModel):
    midterm_score: Decimal | None
    final_score: Decimal | None
    average_score: Decimal | None = Field(deprecated=True, description="KQ02: luôn trả null")
    comment: str | None
    updated_at: datetime


class StudentClassProgress(EnrollmentDropoutState):
    class_id: UUID
    class_name: str
    course_id: UUID
    course_name: str
    class_status: str
    passing_score: Decimal | None
    outcome_status: OutcomeStatus
    enrollment_status: Literal["active", "cancelled"]
    enrolled_at: datetime
    cancelled_at: datetime | None
    result: ProgressResult | None
    attendance: ProgressAttendance


class StudentProgressResponse(BaseModel):
    student_id: UUID
    student_name: str
    student_email: EmailStr
    items: list[StudentClassProgress]
    total: int


class MyClassSummary(EnrollmentDropoutState):
    class_id: UUID
    class_name: str
    course_id: UUID
    course_name: str
    teacher_name: str | None
    teacher_source: Literal["current_assignment", "last_confirmed_session"] | None
    study_pattern: Literal["246", "357"]
    shift_code: Literal["evening_1", "evening_2"]
    class_status: ClassStatus
    enrollment_status: Literal["active", "cancelled"] | None
    start_date: date | None
    end_date: date | None
    required_sessions: int | None = Field(ge=1)
    confirmed_sessions: int = Field(ge=0)
    remaining_to_complete: int | None = Field(ge=0)
    attendance: AttendanceSummary


class MyClassList(BaseModel):
    items: list[MyClassSummary]
    total: int = Field(ge=0)


class ClassStudentProgress(EnrollmentDropoutState):
    student_id: UUID
    student_name: str
    student_email: EmailStr
    passing_score: Decimal | None
    outcome_status: OutcomeStatus
    enrollment_status: Literal["active", "cancelled"]
    enrolled_at: datetime
    cancelled_at: datetime | None
    result: ProgressResult | None
    attendance: ProgressAttendance


class ClassProgressStatistics(BaseModel):
    student_count: int = Field(ge=0)
    active_enrollment_count: int = Field(ge=0)
    results_with_average: int | None = Field(ge=0, deprecated=True, description="KQ02: luôn trả null")
    class_average_score: Decimal | None = Field(deprecated=True, description="KQ02: luôn trả null")
    attendance: ProgressAttendance


class ClassProgressResponse(BaseModel):
    class_id: UUID
    class_name: str
    course_id: UUID
    course_name: str
    class_status: str
    statistics: ClassProgressStatistics
    items: list[ClassStudentProgress]
    total: int
