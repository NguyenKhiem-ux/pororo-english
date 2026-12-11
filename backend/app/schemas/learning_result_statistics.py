from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.english_class import ClassStatus
from app.schemas.learning_result import OutcomeStatus

from app.schemas.registration import EnrollmentDropoutState


class TeachingCompletion(BaseModel):
    required_sessions: int | None = Field(ge=1)
    confirmed_sessions: int = Field(ge=0)
    scheduled_sessions: int = Field(ge=0)
    unconfirmed_sessions: int = Field(ge=0)
    invalid_confirmed_sessions: int = Field(ge=0)
    attendance_conflict_sessions: int = Field(ge=0)
    teaching_complete: bool
    issues: list[Literal["missing_session_target", "session_count_mismatch", "scheduled_sessions", "unconfirmed_sessions", "invalid_confirmed_sessions", "attendance_conflict_sessions"]]


class EvaluationProgress(BaseModel):
    completed: int | None = Field(ge=0)
    total: int | None = Field(ge=0)
    completion_rate: float | None = Field(ge=0, le=100)
    status: Literal["not_due", "not_started", "in_progress", "complete", "no_students", "unknown"]


class ClassResultSummary(BaseModel):
    class_id: UUID
    class_name: str
    course_id: UUID
    course_name: str
    class_status: ClassStatus
    teacher_id: UUID | None
    teacher_name: str | None
    teacher_source: Literal["current_assignment", "last_confirmed_session"] | None
    passing_score: float | None = Field(ge=0, le=10)
    passing_score_source: Literal["completion_snapshot", "current_course"]
    passing_score_known: bool
    current_enrollments: int = Field(ge=0)
    historical_students: int = Field(ge=0)
    evaluation_students: int | None = Field(ge=0)
    evaluation_scope_known: bool
    evaluation_scope_at: datetime | None
    teaching: TeachingCompletion
    can_enter_final_score: bool
    midterm_progress: EvaluationProgress
    final_progress: EvaluationProgress
    comment_progress: EvaluationProgress
    officially_evaluated: int | None = Field(ge=0)
    passed: int | None = Field(ge=0)
    failed: int | None = Field(ge=0)
    not_evaluated: int | None = Field(ge=0)
    pass_rate: float | None = Field(ge=0, le=100)
    missing_final_scores: int | None = Field(ge=0)


class ResultClassList(BaseModel):
    as_of: datetime
    items: list[ClassResultSummary]
    total: int = Field(ge=0)


class StudentResultSummary(EnrollmentDropoutState):
    student_id: UUID
    student_name: str
    student_email: EmailStr
    enrollment_id: UUID
    enrollment_status: Literal["active", "cancelled"] | None
    enrolled_at: datetime | None
    cancelled_at: datetime | None
    enrollment_count: int = Field(ge=1)
    result_id: UUID | None
    midterm_score: float | None = Field(ge=0, le=10)
    final_score: float | None = Field(ge=0, le=10)
    passing_score: float | None = Field(ge=0, le=10)
    comment: str | None
    result_updated_at: datetime | None
    outcome_status: OutcomeStatus
    included_in_evaluation: bool | None
    has_midterm_score: bool
    has_final_score: bool
    has_comment: bool


class ClassResultStudents(BaseModel):
    as_of: datetime
    class_summary: ClassResultSummary
    items: list[StudentResultSummary]
    total: int = Field(ge=0)


class MissingFinalStudent(BaseModel):
    student_id: UUID
    student_name: str
    student_email: EmailStr
    missing_final_reason: str | None


class ClassCompletionCheck(BaseModel):
    as_of: datetime
    class_summary: ClassResultSummary
    can_complete_class: bool
    missing_final_students: list[MissingFinalStudent]
    unexplained_missing_final_count: int = Field(ge=0)
    missing_final_scores_token: str | None
    requires_missing_final_confirmation: bool
