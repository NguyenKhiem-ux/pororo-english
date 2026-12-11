from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.class_sessions import ensure_confirmable, ensure_teacher_confirmation, find_session
from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.attendance import Attendance, AttendanceChange
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.user import User
from app.schemas.attendance import (
    AttendanceBatch,
    AttendanceBatchItem,
    AttendanceBatchResponse,
    AttendanceListResponse,
    AttendanceMark,
    AttendanceResponse,
    AttendanceRosterResponse,
    AttendanceStatistics,
    AttendanceStatus,
)
from app.schemas.attendance_statistics import HistoryStatus, PageSize, PersonalAttendanceClassList, PersonalAttendanceHistory
from app.services.attendance_statistics import personal_attendance_classes, personal_attendance_history
from app.services.session_lifecycle import eligible_enrollment_statement, session_start_utc
from app.services.scheduling_rules import apply_schedule_lock_timeout


router = APIRouter(tags=["Attendance"])
CONFLICT = "Du lieu diem danh bi trung hoac xung dot"


def ensure_teacher_or_admin(item: ClassSession, user: User) -> None:
    if user.role == "admin" or (user.role == "teacher" and item.teacher_id == user.id):
        return
    raise HTTPException(status_code=403, detail="Ban khong duoc quan ly diem danh buoi hoc nay")


def ensure_markable(item: ClassSession, user: User) -> None:
    if item.english_class.status == "pending":
        raise HTTPException(status_code=409, detail="Lớp vẫn Chờ mở, chưa được điểm danh")
    if item.status == "cancelled":
        raise HTTPException(status_code=409, detail="Khong the diem danh buoi hoc da huy")
    if datetime.now(timezone.utc) < session_start_utc(item):
        raise HTTPException(status_code=409, detail="Khong the diem danh buoi hoc trong tuong lai")
    if user.role == "teacher" and item.english_class.status == "completed":
        raise HTTPException(status_code=409, detail="Lop da hoan thanh va khoa tong ket; chi Admin duoc xu ly ngoai le")


def save_attendances(db: Session, session_id: UUID, rows: list[AttendanceBatchItem], actor: User) -> list[AttendanceResponse]:
    with database_write(db, CONFLICT):
        apply_schedule_lock_timeout(db)
        current = find_session(db, session_id)
        find_class(db, current.class_id, lock=True)
        item = find_session(db, session_id, lock=True)
        ensure_teacher_or_admin(item, actor)
        ensure_markable(item, actor)
        ids = [row.student_id for row in rows]
        students = {student.id: student for student in db.scalars(select(User).where(User.id.in_(ids)))}
        eligible = set(db.scalars(eligible_enrollment_statement(item).with_only_columns(
            Enrollment.student_id, maintain_column_froms=True,
        ).where(Enrollment.student_id.in_(ids))))
        for index, row in enumerate(rows):
            student = students.get(row.student_id)
            if student is None:
                raise HTTPException(status_code=404, detail=f"Không tìm thấy học viên {row.student_id}")
            if student.role != "student" or row.student_id not in eligible:
                raise HTTPException(status_code=409, detail=[{
                    "loc": ["body", "items", index, "student_id"],
                    "msg": "Học viên không thuộc phạm vi ghi danh hợp lệ tại thời điểm buổi học",
                }])
        stored = {row.student_id: row for row in db.scalars(select(Attendance).where(
            Attendance.session_id == item.id, Attendance.student_id.in_(ids),
        ).order_by(Attendance.student_id).with_for_update(of=Attendance).execution_options(populate_existing=True)).unique()}
        changes = []
        now = datetime.now(timezone.utc)
        for row in rows:
            attendance = stored.get(row.student_id)
            previous = (attendance.status, attendance.note) if attendance is not None else (None, None)
            if previous == (row.status, row.note):
                continue
            if attendance is None:
                attendance = Attendance(session_id=item.id, student_id=row.student_id)
                db.add(attendance)
            attendance.status, attendance.note = row.status, row.note
            attendance.marked_by, attendance.marked_at = actor.id, now
            if item.confirmed_at is not None:
                changes.append((attendance, previous))
        db.flush()
        for attendance, (old_status, old_note) in changes:
            db.add(AttendanceChange(
                attendance_id=attendance.id, changed_by=actor.id, changed_at=now,
                old_status=old_status, new_status=attendance.status, old_note=old_note, new_note=attendance.note,
            ))
        db.flush()
        saved = {row.student_id: row for row in db.scalars(select(Attendance).where(
            Attendance.session_id == item.id, Attendance.student_id.in_(ids),
        ).execution_options(populate_existing=True)).unique()}
        response = [AttendanceResponse.model_validate(saved[row.student_id]) for row in rows]
    return response


def scoped_conditions(
    user: User,
    student_id: UUID | None,
    class_id: UUID | None,
    session_id: UUID | None,
    date_from: date | None,
    date_to: date | None,
):
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="Khoang ngay khong hop le")
    conditions = []
    if class_id is not None:
        conditions.append(ClassSession.class_id == class_id)
    if session_id is not None:
        conditions.append(Attendance.session_id == session_id)
    if date_from is not None:
        conditions.append(ClassSession.session_date >= date_from)
    if date_to is not None:
        conditions.append(ClassSession.session_date <= date_to)
    if user.role == "admin":
        if student_id is not None:
            conditions.append(Attendance.student_id == student_id)
    elif user.role == "teacher":
        conditions.append(ClassSession.teacher_id == user.id)
        if student_id is not None:
            conditions.append(Attendance.student_id == student_id)
    else:
        if student_id is not None and student_id != user.id:
            raise HTTPException(status_code=403, detail="Khong duoc xem diem danh cua hoc vien khac")
        conditions.append(Attendance.student_id == user.id)
    return conditions


@router.get("/class-sessions/{session_id}/attendance", response_model=AttendanceRosterResponse)
def get_session_attendance(
    session_id: UUID,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    item = find_session(db, session_id)
    ensure_teacher_or_admin(item, user)
    enrollments = db.scalars(
        eligible_enrollment_statement(item).order_by(User.full_name, Enrollment.student_id, Enrollment.enrolled_at.desc(), Enrollment.id)
    ).unique().all()
    # Overlapping historical enrollments still represent one student in this session.
    by_student = {}
    for enrollment in enrollments:
        by_student.setdefault(enrollment.student_id, enrollment)
    enrollments = list(by_student.values())
    student_ids = [enrollment.student_id for enrollment in enrollments]
    attendance_by_student = {}
    if student_ids:
        attendance_by_student = {
            attendance.student_id: attendance
            for attendance in db.scalars(select(Attendance).where(
                Attendance.session_id == item.id,
                Attendance.student_id.in_(student_ids),
            )).unique().all()
        }
    rows = [{
        "enrollment_id": enrollment.id,
        "is_dropped_out": enrollment.is_dropped_out, "dropped_out_at": enrollment.dropped_out_at, "dropped_out_by": enrollment.dropped_out_by,
        "student_id": enrollment.student_id,
        "student_name": enrollment.student_name,
        "student_email": enrollment.student_email,
        "enrolled_at": enrollment.enrolled_at,
        "cancelled_at": enrollment.cancelled_at,
        "attendance": attendance_by_student.get(enrollment.student_id),
    } for enrollment in enrollments]
    mark_reason = confirm_reason = None
    try:
        ensure_markable(item, user)
    except HTTPException as exc:
        mark_reason = str(exc.detail)
    if user.role != "teacher":
        confirm_reason = "Chỉ giáo viên phụ trách được xác nhận giảng dạy"
    else:
        try:
            ensure_teacher_confirmation(db, item, user)
            ensure_confirmable(db, item)
        except HTTPException as exc:
            confirm_reason = str(exc.detail)
    return {"items": rows, "total": len(rows), "can_mark": mark_reason is None,
            "mark_block_reason": mark_reason, "can_confirm": confirm_reason is None,
            "confirm_block_reason": confirm_reason}


@router.put("/class-sessions/{session_id}/attendance/{student_id}", response_model=AttendanceResponse)
def mark_one(
    session_id: UUID,
    student_id: UUID,
    data: AttendanceMark,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    row = AttendanceBatchItem(student_id=student_id, **data.model_dump())
    return save_attendances(db, session_id, [row], user)[0]


@router.put("/class-sessions/{session_id}/attendance", response_model=AttendanceBatchResponse)
def mark_batch(
    session_id: UUID,
    data: AttendanceBatch,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    attendances = save_attendances(db, session_id, data.items, user)
    return {"items": attendances, "total": len(attendances)}


@router.get("/attendance/me/classes", response_model=PersonalAttendanceClassList)
def list_my_attendance_classes(
    student: User = Depends(require_roles("student")), db: Session = Depends(get_db),
):
    return {"items": personal_attendance_classes(db, student.id)}


@router.get("/attendance/me/classes/{class_id}/history", response_model=PersonalAttendanceHistory)
def my_attendance_history(
    class_id: UUID, status: HistoryStatus | None = None, limit: PageSize = Query(default=10),
    offset: int = Query(default=0, ge=0),
    student: User = Depends(require_roles("student")), db: Session = Depends(get_db),
):
    return personal_attendance_history(db, class_id, student.id, limit, offset, status=status)


@router.get("/attendance", response_model=AttendanceListResponse)
def list_attendance(
    student_id: UUID | None = None,
    class_id: UUID | None = None,
    session_id: UUID | None = None,
    status: AttendanceStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("admin", "teacher", "student")),
    db: Session = Depends(get_db),
):
    conditions = scoped_conditions(user, student_id, class_id, session_id, date_from, date_to)
    if status is not None:
        conditions.append(Attendance.status == status)
    base = select(Attendance).join(ClassSession, ClassSession.id == Attendance.session_id).where(*conditions)
    items = db.scalars(base.order_by(ClassSession.session_date.desc(), Attendance.student_id).offset(offset).limit(limit)).unique().all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {"items": items, "total": total}


@router.get("/attendance/statistics", response_model=AttendanceStatistics)
def attendance_statistics(
    student_id: UUID | None = None,
    class_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    user: User = Depends(require_roles("admin", "teacher", "student")),
    db: Session = Depends(get_db),
):
    conditions = scoped_conditions(user, student_id, class_id, None, date_from, date_to)
    row = db.execute(select(
        func.sum(case((Attendance.status == "present", 1), else_=0)),
        func.sum(case((Attendance.status == "absent", 1), else_=0)),
        func.sum(case((Attendance.status == "excused", 1), else_=0)),
        func.count(Attendance.id),
    ).join(ClassSession, ClassSession.id == Attendance.session_id).where(*conditions)).one()
    present, absent, excused, total = (int(value or 0) for value in row)
    rate = round(present * 100 / total, 2) if total else 0.0
    return {
        "present": present,
        "absent": absent,
        "excused": excused,
        "total_marked": total,
        "attendance_rate": rate,
    }
