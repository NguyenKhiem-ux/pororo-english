from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from app.schemas.english_class import ClassStatus


Score = Decimal | None
OutcomeStatus = Literal["in_progress", "not_evaluated", "passed", "failed"]
EDITABLE_FIELDS = frozenset({"midterm_score", "final_score", "comment", "missing_final_reason"})

from app.schemas.registration import EnrollmentDropoutState


class LearningResultPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    midterm_score: Score = Field(default=None, ge=0, le=10, allow_inf_nan=False)
    final_score: Score = Field(default=None, ge=0, le=10, allow_inf_nan=False)
    missing_final_reason: str | None = Field(default=None, min_length=1, max_length=1000)
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def empty_comment_is_none(cls, value: str | None):
        return value or None

    @model_validator(mode="after")
    def require_change(self) -> Self:
        if not (self.model_fields_set & EDITABLE_FIELDS):
            raise ValueError("Phai cung cap it nhat mot truong can cap nhat")
        return self


class LearningResultBatchItem(LearningResultPatch):
    student_id: UUID


class LearningResultBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[LearningResultBatchItem] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def unique_students(self) -> Self:
        ids = [item.student_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Moi hoc vien chi duoc xuat hien mot lan")
        return self


class LearningResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    class_id: UUID
    class_name: str
    student_id: UUID
    student_name: str
    student_email: EmailStr
    midterm_score: Decimal | None
    final_score: Decimal | None
    average_score: Decimal | None = Field(deprecated=True, description="KQ02: không còn tính điểm trung bình; luôn trả null")
    passing_score: Decimal | None
    outcome_status: OutcomeStatus
    comment: str | None
    updated_by: UUID
    updater_name: str
    created_at: datetime
    updated_at: datetime


class LearningResultListResponse(BaseModel):
    items: list[LearningResultResponse]
    total: int


class ManagedLearningResultResponse(LearningResultResponse):
    missing_final_reason: str | None


class LearningResultBatchResponse(BaseModel):
    items: list[ManagedLearningResultResponse]
    total: int


class LearningResultRosterItem(EnrollmentDropoutState):
    enrollment_id: UUID
    enrollment_status: str
    student_id: UUID
    student_name: str
    student_email: EmailStr
    passing_score: Decimal | None
    outcome_status: OutcomeStatus
    result: ManagedLearningResultResponse | None


class LearningResultRosterResponse(BaseModel):
    items: list[LearningResultRosterItem]
    total: int
    class_status: ClassStatus
    can_edit_results: bool
    can_enter_final_score: bool
    final_score_entry_issues: list[str]
