from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.classes import find_class
from app.api.registration_common import add_history, find_request, lock_course
from app.api.learning_results import ensure_class_manager, teacher_assignment_statement
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.attendance_statistics import AttendanceLevel, HistoryStatus, PageSize, TeacherAttendanceHistory, TeacherClassAttendanceStudents
from app.schemas.english_class import ClassStatus
from app.schemas.teacher_class import TeacherClassListResponse, TeacherClassResponse, TeacherClassStudentList
from app.schemas.teacher_class import EnrollmentDropoutUpdate
from app.schemas.registration import EnrollmentResponse
from app.services.attendance_statistics import class_student_statistics, student_attendance_history
from app.services.session_lifecycle import session_progress, teaching_completion, teaching_progress_query
from app.services.scheduling_rules import apply_schedule_lock_timeout


router = APIRouter(prefix="/teacher/classes", tags=["Teacher - Classes"])


def class_query(teacher_id: UUID):
    assigned = teacher_assignment_statement(teacher_id).with_only_columns(TeacherAssignment.class_id)
    return select(
        EnglishClass.id, EnglishClass.name, EnglishClass.course_id, Course.name.label("course_name"),
        EnglishClass.study_pattern, EnglishClass.shift_code, EnglishClass.status,
        EnglishClass.start_date, EnglishClass.end_date, EnglishClass.total_sessions_snapshot,
    ).select_from(EnglishClass).join(Course, Course.id == EnglishClass.course_id).where(EnglishClass.id.in_(assigned))


def class_responses(db: Session, rows) -> list[dict]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    students = dict(db.execute(select(Enrollment.class_id, func.count()).where(
        Enrollment.class_id.in_(ids), Enrollment.status == "active",
    ).group_by(Enrollment.class_id)).all())
    progress = {row.class_id: row for row in db.execute(
        teaching_progress_query(ids, datetime.now(timezone.utc)),
    ).mappings()}
    items = []
    for row in rows:
        teaching = teaching_completion(row.total_sessions_snapshot, progress.get(row.id, {}))
        required, confirmed = teaching["required_sessions"], teaching["confirmed_sessions"]
        items.append({
            **dict(row), "start_date": None if row.status == "pending" else row.start_date,
            "end_date": None if row.status == "pending" else row.end_date,
            "active_students": students.get(row.id, 0), "required_sessions": required,
            "confirmed_sessions": confirmed,
            "remaining_to_complete": max(required - confirmed, 0) if required is not None else None,
        })
    return items


@router.get("", response_model=TeacherClassListResponse)
def list_classes(
    q: str = Query(default="", max_length=150), course_id: UUID | None = None,
    status: ClassStatus | None = None, include_completed: bool = False,
    limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db),
):
    base = class_query(user.id)
    courses = db.execute(base.with_only_columns(
        Course.id, Course.name, maintain_column_froms=True,
    ).distinct().order_by(Course.name, Course.id)).mappings().all()
    if q.strip():
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        base = base.where(EnglishClass.name.ilike(pattern, escape="\\"))
    if course_id is not None:
        base = base.where(EnglishClass.course_id == course_id)
    if status is not None:
        base = base.where(EnglishClass.status == status)
    elif not include_completed:
        base = base.where(EnglishClass.status.in_(("pending", "ongoing")))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.execute(base.order_by(
        case((EnglishClass.status == "ongoing", 0), (EnglishClass.status == "pending", 1), else_=2),
        EnglishClass.created_at.desc(), EnglishClass.id,
    ).offset(offset).limit(limit)).mappings().all()
    return {"items": class_responses(db, rows), "total": total, "courses": courses}


@router.get("/{class_id}", response_model=TeacherClassResponse)
def class_detail(class_id: UUID, user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db)):
    ensure_class_manager(db, class_id, user)
    rows = db.execute(class_query(user.id).where(EnglishClass.id == class_id)).mappings().all()
    if not rows:
        raise HTTPException(status_code=403, detail="Bạn không còn phân công hợp lệ cho lớp này")
    return class_responses(db, rows)[0]


@router.get("/{class_id}/students", response_model=TeacherClassStudentList)
def class_students(
    class_id: UUID, limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db),
):
    ensure_class_manager(db, class_id, user)
    item = find_class(db, class_id)
    ranked = select(
        User.id.label("student_id"), User.full_name.label("student_name"),
        Enrollment.status.label("enrollment_status"),
        Enrollment.id.label("enrollment_id"), Enrollment.dropped_out_at, Enrollment.dropped_out_by,
        Enrollment.dropped_out_at.is_not(None).label("is_dropped_out"),
        func.row_number().over(partition_by=Enrollment.student_id, order_by=(
            case((Enrollment.status == "active", 0), else_=1), Enrollment.enrolled_at.desc(), Enrollment.id.desc(),
        )).label("position"),
    ).select_from(Enrollment).join(User, User.id == Enrollment.student_id).where(Enrollment.class_id == class_id)
    if item.status != "completed":
        ranked = ranked.where(Enrollment.status == "active")
    history = ranked.subquery()
    base = select(*(history.c[name] for name in ("student_id", "student_name", "enrollment_status", "enrollment_id", "dropped_out_at", "dropped_out_by", "is_dropped_out"))).where(history.c.position == 1)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.execute(base.order_by(history.c.student_name, history.c.student_id).offset(offset).limit(limit)).mappings().all()
    return {"items": rows, "total": total, "class_status": item.status, "completed_sessions": session_progress(db, item).completed_sessions}


@router.patch("/{class_id}/enrollments/{enrollment_id}/dropout", response_model=EnrollmentResponse)
def update_enrollment_dropout(
    class_id: UUID, enrollment_id: UUID, data: EnrollmentDropoutUpdate,
    user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db),
):
    with database_write(db, "Ghi danh hoặc trạng thái lớp đã thay đổi; chưa lưu thao tác bỏ học. Vui lòng tải lại."):
        apply_schedule_lock_timeout(db)
        initial = db.scalar(select(Enrollment).where(Enrollment.id == enrollment_id, Enrollment.class_id == class_id))
        if initial is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy ghi danh trong lớp này")
        lock_course(db, initial.english_class.course_id)
        db.scalar(select(User).where(User.id == initial.student_id).with_for_update(of=User))
        item = find_class(db, class_id, lock=True)
        ensure_class_manager(db, class_id, user, lock=True)
        request = find_request(db, initial.request_id, lock=True)
        enrollment = db.scalar(select(Enrollment).where(Enrollment.id == enrollment_id)
                               .with_for_update(of=Enrollment).execution_options(populate_existing=True))
        if item.status != "ongoing" or enrollment.status != "active":
            raise HTTPException(status_code=409, detail="Chỉ được đánh dấu hoặc hoàn tác bỏ học khi lớp đang học và ghi danh còn active.")
        if request.student_id != enrollment.student_id or request.requested_course_id != item.course_id:
            raise HTTPException(status_code=409, detail="Liên kết yêu cầu/ghi danh cũ không nhất quán; không tự sửa hồ sơ.")
        if enrollment.is_dropped_out == data.is_dropped_out:
            raise HTTPException(status_code=409, detail="Trạng thái bỏ học đã được cập nhật; hãy tải lại danh sách.")
        if data.is_dropped_out and session_progress(db, item).completed_sessions < 3:
            raise HTTPException(status_code=409, detail="Lớp phải hoàn thành ít nhất 3 buổi mới được đánh dấu bỏ học.")
        enrollment.dropped_out_at = datetime.now(timezone.utc) if data.is_dropped_out else None
        enrollment.dropped_out_by = user.id if data.is_dropped_out else None
        add_history(db, request, user, "dropout_marked" if data.is_dropped_out else "dropout_reversed", request.status,
                    item.id, "Giáo viên đánh dấu học viên bỏ học" if data.is_dropped_out else "Giáo viên hoàn tác bỏ học", enrollment_id=enrollment.id)
    db.refresh(enrollment)
    return enrollment


@router.get("/{class_id}/attendance-statistics", response_model=TeacherClassAttendanceStudents)
def class_attendance_statistics(
    class_id: UUID, q: str = Query(default="", max_length=150), level: AttendanceLevel | None = None,
    limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db),
):
    ensure_class_manager(db, class_id, user)
    return class_student_statistics(db, class_id, q, limit, offset, level=level, names_only=True)


@router.get("/{class_id}/attendance-statistics/students/{student_id}/history", response_model=TeacherAttendanceHistory)
def class_student_history(
    class_id: UUID, student_id: UUID, status: HistoryStatus | None = None,
    limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db),
):
    ensure_class_manager(db, class_id, user)
    return student_attendance_history(db, class_id, student_id, limit, offset, status=status, oldest_first=True)
