from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.english_class import ClassListItem, ClassStatus, ClassCreationCourse, StudyPattern, ShiftCode


RequestStatus = Literal[
    "pending", "awaiting_student_confirmation", "student_confirmed", "approved", "rejected", "cancelled"
]


class RegistrationClassResponse(BaseModel):
    id: UUID
    name: str
    course_id: UUID
    course_name: str
    study_pattern: str
    shift_code: str
    max_students: int
    active_enrollments: int
    remaining_slots: int


class RegistrationClassListResponse(BaseModel):
    items: list[RegistrationClassResponse]
    total: int


class RegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course_id: UUID
    study_pattern: StudyPattern
    shift_code: ShiftCode


class ProposalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    class_id: UUID
    note: str | None = Field(default=None, max_length=500)


class RegistrationApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionNote(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    note: str | None = Field(default=None, max_length=500)


class PreferenceHistory(BaseModel):
    old_study_pattern: StudyPattern | None = None
    new_study_pattern: StudyPattern | None = None
    old_shift_code: ShiftCode | None = None
    new_shift_code: ShiftCode | None = None


class RequestHistoryResponse(PreferenceHistory):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    actor_id: UUID
    actor_name: str
    action: str
    from_status: str | None
    to_status: str
    related_class_id: UUID | None
    enrollment_id: UUID | None
    note: str | None
    created_at: datetime


class RegistrationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    student_id: UUID
    student_name: str
    student_email: EmailStr
    student_phone: str | None
    requested_class_id: UUID | None
    requested_class_name: str | None
    requested_course_id: UUID
    requested_course_name: str
    course_id: UUID | None
    study_pattern: StudyPattern | None
    shift_code: ShiftCode | None
    proposed_class_id: UUID | None
    proposed_class_name: str | None
    status: RequestStatus
    reviewed_by: UUID | None
    reviewer_name: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    history: list[RequestHistoryResponse]


class RegistrationRequestListResponse(BaseModel):
    items: list[RegistrationRequestResponse]
    total: int


class EnrollmentDropoutState(BaseModel):
    is_dropped_out: bool = False
    dropped_out_at: datetime | None = None
    dropped_out_by: UUID | None = None


class EnrollmentResponse(EnrollmentDropoutState):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    request_id: UUID
    student_id: UUID
    student_name: str
    student_email: EmailStr
    class_id: UUID
    class_name: str
    status: Literal["active", "cancelled"]
    enrolled_at: datetime
    cancelled_at: datetime | None
    cancelled_by: UUID | None


class EnrollmentListResponse(BaseModel):
    items: list[EnrollmentResponse]
    total: int


class RegistrationRequestDetailResponse(RegistrationRequestResponse):
    requested_class: ClassListItem | None
    teacher_name: str | None
    enrollment: EnrollmentResponse | None


class StudentRegistrationCourse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    code: str | None
    program: str
    standard_tuition: Decimal
    duration_months: int
    total_sessions: int | None


class StudentRegistrationCatalog(BaseModel):
    items: list[StudentRegistrationCourse]
    total: int
    registration_block_reason: str | None


class StudentRequestSummary(BaseModel):
    id: UUID
    requested_class_id: UUID | None
    requested_class_name: str | None
    requested_course_id: UUID
    course_name: str
    study_pattern: str
    shift_code: str
    status: RequestStatus
    created_at: datetime


class StudentRequestPage(BaseModel):
    items: list[StudentRequestSummary]
    total: int
    counts: dict[RequestStatus, int]


class StudentRequestEvent(PreferenceHistory):
    id: UUID
    action: str
    to_status: RequestStatus
    created_at: datetime
    note: str | None


class StudentRequestDetail(StudentRequestSummary):
    proposed_class_name: str | None
    reviewed_at: datetime | None
    enrollment_class_id: UUID | None
    enrollment_class_name: str | None
    enrollment_status: Literal["active", "cancelled"] | None
    enrollment_class_status: ClassStatus | None
    history: list[StudentRequestEvent]


class DemandGroup(BaseModel):
    course_id: UUID
    course_name: str
    study_pattern: StudyPattern
    shift_code: ShiftCode
    waiting_students: int
    oldest_registration_at: datetime
    newest_registration_at: datetime
    default_min_students: int | None
    minimum_reached: bool | None


class DemandSummary(BaseModel):
    groups: list[DemandGroup]
    courses: list[ClassCreationCourse]
    total_waiting_students: int
    total_groups: int
    groups_at_minimum: int


class ClassAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    request_ids: list[UUID] = Field(min_length=1, max_length=100)
    reservation_id: UUID | None = None


class DemandPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    study_pattern: StudyPattern
    shift_code: ShiftCode
    student_agreed: Literal[True]
    note: str = Field(min_length=1, max_length=500)


class DemandCancellation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    student_agreed: Literal[True]
    note: str = Field(min_length=1, max_length=500)
