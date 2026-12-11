from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.schemas.english_class import ClassStatus


def _page_size(value: int) -> int:
    if value not in (10, 20, 50):
        raise ValueError("Số dòng mỗi trang phải là 10, 20 hoặc 50")
    return value


PageSize = Annotated[int, Field(json_schema_extra={"enum": [10, 20, 50]}), AfterValidator(_page_size)]
AttendanceLevel = Literal["good", "attention", "warning", "not_evaluated"]
HistoryStatus = Literal["present", "excused", "absent", "missing"]

from app.schemas.registration import EnrollmentDropoutState


class AttendanceSummary(BaseModel):
    total_required: int | None = Field(ge=0)
    present: int | None = Field(ge=0)
    excused: int | None = Field(ge=0)
    absent: int | None = Field(ge=0)
    missing: int | None = Field(ge=0)
    excluded_attendance: int = Field(ge=0)
    unlinked_attendance: int = Field(ge=0)
    enrollment_scope_known: bool
    attendance_rate: float | None = Field(ge=0, le=100)
    warning_level: AttendanceLevel
    data_status: Literal["complete", "no_data", "incomplete"]
    data_issues: list[Literal["invalid_enrollment_history", "missing_enrollment_history", "missing_attendance"]]


class ClassAttendanceSummary(BaseModel):
    class_id: UUID
    class_name: str
    course_id: UUID
    course_name: str
    class_status: ClassStatus
    teacher_id: UUID | None
    teacher_name: str | None
    teacher_source: Literal["current_assignment", "last_confirmed_session"] | None
    current_enrollments: int = Field(ge=0)
    historical_students: int = Field(ge=0)
    confirmed_sessions: int = Field(ge=0)
    attendance: AttendanceSummary


class ClassAttendanceList(BaseModel):
    as_of: datetime
    items: list[ClassAttendanceSummary]
    total: int = Field(ge=0)


class StudentAttendanceSummary(EnrollmentDropoutState):
    student_id: UUID
    student_name: str
    student_email: EmailStr
    enrollment_id: UUID
    enrollment_status: Literal["active", "cancelled"] | None
    enrolled_at: datetime | None
    cancelled_at: datetime | None
    enrollment_count: int = Field(ge=1)
    attendance: AttendanceSummary


class ClassAttendanceStudents(BaseModel):
    as_of: datetime
    class_summary: ClassAttendanceSummary
    students_below_70: int = Field(ge=0)
    items: list[StudentAttendanceSummary]
    total: int = Field(ge=0)


class StudentAttendanceHistoryItem(BaseModel):
    session_id: UUID
    session_date: date
    shift_code: Literal["evening_1", "evening_2"]
    session_type: Literal["regular", "makeup"]
    attendance_status: HistoryStatus
    note: str | None


class StudentAttendanceHistory(BaseModel):
    as_of: datetime
    class_summary: ClassAttendanceSummary
    student: StudentAttendanceSummary
    history_scope_complete: bool
    items: list[StudentAttendanceHistoryItem]
    total: int = Field(ge=0)


class TeacherAttendanceStudent(EnrollmentDropoutState):
    student_id: UUID
    student_name: str
    enrollment_status: Literal["active", "cancelled"] | None
    attendance: AttendanceSummary


class TeacherClassAttendanceStudents(ClassAttendanceStudents):
    items: list[TeacherAttendanceStudent]


class TeacherAttendanceHistoryItem(StudentAttendanceHistoryItem):
    start_time: time
    end_time: time
    room_name: str | None


class TeacherAttendanceHistory(StudentAttendanceHistory):
    student: TeacherAttendanceStudent
    items: list[TeacherAttendanceHistoryItem]
    status_counts: dict[HistoryStatus, int]


class PersonalAttendanceClass(BaseModel):
    class_id: UUID
    class_name: str
    course_name: str
    class_status: ClassStatus
    start_date: date | None
    has_active_enrollment: bool


class PersonalAttendanceClassList(BaseModel):
    items: list[PersonalAttendanceClass]


class PersonalAttendanceHistoryItem(StudentAttendanceHistoryItem):
    class_id: UUID
    class_name: str
    start_time: time
    end_time: time


class PersonalAttendanceHistory(BaseModel):
    items: list[PersonalAttendanceHistoryItem]
    total: int = Field(ge=0)
