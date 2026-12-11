from collections import Counter
from dataclasses import asdict
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.class_sessions import find_session
from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.core.transactions import unique_violation_message
from app.database import get_db
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.enrollment import Enrollment
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.class_session import SessionMakeup, SessionResponse
from app.schemas.scheduling import Shift, WeekPlan, WeekSession
from app.services.scheduling_rules import (
    SLOT_CONFLICT_MESSAGES, SlotRejected, check_candidate, check_class_slot, lock_room, lock_teacher, new_scheduled_session,
    require_room_change_allowed, require_schedulable_class, schedule_write, session_responses,
)
from app.services.session_lifecycle import check_session_quota, session_progress, session_progresses


router = APIRouter(prefix="/scheduling", tags=["Weekly Scheduling"])
TARGET_REACHED_DETAIL = "Chưa cấu hình hoặc đã đủ tổng số buổi của lớp"


def week_range(week_start: date) -> date:
    if week_start.weekday() != 0:
        raise HTTPException(status_code=422, detail="Tuần phải bắt đầu từ thứ Hai")
    return week_start + timedelta(days=6)


@router.get("/classes")
def scheduling_classes(
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    classes = db.scalars(select(EnglishClass).where(EnglishClass.status.in_(("pending", "ongoing"))).order_by(EnglishClass.name)).unique().all()
    assignments = {row.class_id: row for row in db.scalars(select(TeacherAssignment).where(TeacherAssignment.status == "active")).unique().all()}
    counts = dict(db.execute(select(Enrollment.class_id, func.count()).where(
        Enrollment.status == "active",
    ).group_by(Enrollment.class_id)).all())
    progresses = session_progresses(db, classes)
    rows = []
    for item in classes:
        progress = progresses[item.id]
        assignment = assignments.get(item.id)
        valid_teacher = assignment is not None and assignment.cancelled_at is None and (
            assignment.teacher.role == "teacher" and assignment.teacher.status == "active"
            and assignment.study_pattern == item.study_pattern and assignment.shift_code == item.shift_code
        )
        start_issues = []
        if counts.get(item.id, 0) < item.min_students:
            start_issues.append(f"Chưa đủ sĩ số tối thiểu: {counts.get(item.id, 0)}/{item.min_students} học viên")
        if not valid_teacher:
            start_issues.append("Chưa có giáo viên hợp lệ")
        rows.append({
            "id": item.id, "name": item.name, "status": item.status,
            "course_id": item.course_id, "course_name": item.course_name,
            "teacher_name": assignments[item.id].teacher_name if item.id in assignments else None,
            "teacher_id": assignments[item.id].teacher_id if item.id in assignments else None,
            "snapshot_set": item.total_sessions_snapshot is not None,
            **asdict(progress), "scheduled": progress.scheduled_sessions,
            "completed": progress.completed_sessions,
            "study_pattern": item.study_pattern, "shift_code": item.shift_code,
            "start_date": item.start_date, "end_date": item.end_date, "max_students": item.max_students,
            "active_students": counts.get(item.id, 0), "min_students": item.min_students,
            "start_warning": "; ".join(start_issues) if item.status == "pending" and start_issues else None,
            "can_schedule": item.status == "ongoing" and valid_teacher
                and item.start_date is not None and item.end_date is not None
                and progress.available_to_schedule is not None and progress.available_to_schedule > 0,
        })
    return {"items": rows}


@router.get("/classes/{class_id}/progress")
def class_progress(
    class_id: UUID,
    user: User = Depends(require_roles("admin", "consultant", "teacher", "student")),
    db: Session = Depends(get_db),
):
    item = find_class(db, class_id)
    if user.role == "teacher" and not db.scalar(select(TeacherAssignment.id).where(
        TeacherAssignment.class_id == class_id, TeacherAssignment.teacher_id == user.id,
        TeacherAssignment.status == "active",
    ).limit(1)):
        raise HTTPException(status_code=403, detail="Không được xem tiến độ lớp này")
    if user.role == "student" and not db.scalar(select(Enrollment.id).where(
        Enrollment.class_id == class_id, Enrollment.student_id == user.id,
        Enrollment.status == "active",
    ).limit(1)):
        raise HTTPException(status_code=403, detail="Không được xem tiến độ lớp này")
    return {"class_id": class_id, "snapshot_set": item.total_sessions_snapshot is not None, **asdict(session_progress(db, item))}


@router.get("/rooms")
def scheduling_rooms(
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    rooms = db.scalars(select(Room).where(Room.status == "active", Room.deleted_at.is_(None)).order_by(Room.name)).all()
    return {"items": [{"id": room.id, "name": room.name, "capacity": room.capacity} for room in rooms]}


@router.get("/week")
def get_week(
    week_start: date,
    class_id: UUID | None = None,
    user: User = Depends(require_roles("admin", "consultant", "teacher", "student")),
    db: Session = Depends(get_db),
):
    end = week_range(week_start)
    conditions = [ClassSession.session_date.between(week_start, end)]
    if class_id is not None:
        conditions.append(ClassSession.class_id == class_id)
    if user.role == "teacher":
        conditions.append(ClassSession.teacher_id == user.id)
    if user.role == "student":
        conditions.append(select(Enrollment.id).where(
            Enrollment.class_id == ClassSession.class_id, Enrollment.student_id == user.id,
            Enrollment.status == "active",
        ).exists())
    rows = db.scalars(select(ClassSession).where(*conditions).order_by(ClassSession.session_date, ClassSession.start_time)).unique().all()
    return {"items": session_responses(db, rows, user.role), "total": len(rows)}


@router.get("/availability")
def availability(
    class_id: UUID, session_date: date, shift_code: Shift, room_id: UUID,
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    candidate = WeekSession(class_id=class_id, session_date=session_date, shift_code=shift_code, room_id=room_id)
    item = find_class(db, class_id)
    assignment = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id == class_id, TeacherAssignment.status == "active"))
    room = db.get(Room, room_id)
    try:
        check_candidate(db, candidate, item, assignment, room, 1)
        progress = session_progress(db, item)
        if progress.total_sessions is None or progress.available_to_schedule == 0:
            raise SlotRejected("TARGET_REACHED", TARGET_REACHED_DETAIL)
    except SlotRejected as exc:
        return {"available": False, "detail": exc.detail, "reason_code": exc.reason_code}
    return {"available": True, "detail": "Có thể lập lịch", "reason_code": "AVAILABLE"}


def room_option_slot_issue(
    db: Session, item: EnglishClass, session_date: date, shift_code: str, purpose: str,
    session: ClassSession | None, actor_role: str, occupied: list,
) -> SlotRejected | None:
    try:
        if purpose == "room_change":
            require_room_change_allowed(db, session, actor_role)
            return None
        assignment = db.scalar(select(TeacherAssignment).where(
            TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active",
        ))
        check_class_slot(item, assignment, session_date, shift_code, "", regular=purpose == "regular")
        if any(row.class_id == item.id for row in occupied):
            raise SlotRejected("CLASS_BUSY", f"Lớp {item.name} đã có buổi học vào ngày và ca này")
        busy_teacher = next((row for row in occupied if row.teacher_id == assignment.teacher_id), None)
        if busy_teacher is not None:
            raise SlotRejected("TEACHER_BUSY", f"Giáo viên đã dạy lớp {busy_teacher.class_name} vào ngày và ca này")
        progress = session_progress(db, item)
        if progress.total_sessions is None or progress.available_to_schedule == 0:
            raise SlotRejected("TARGET_REACHED", TARGET_REACHED_DETAIL)
    except SlotRejected as exc:
        return exc
    return None


def room_option(room: Room, item: EnglishClass, occupied_by: dict, current_room_id: UUID | None, issue: SlotRejected | None) -> tuple[str, str | None]:
    if room.id == current_room_id:
        return "CURRENT_ROOM", "Phòng hiện tại của buổi học"
    if room.status != "active":
        return "ROOM_UNAVAILABLE", "Phòng đang ngừng hoạt động"
    if room.id in occupied_by:
        return "ROOM_OCCUPIED", f"Đang được lớp {occupied_by[room.id]} sử dụng"
    if room.capacity < item.max_students:
        return "ROOM_TOO_SMALL", f"Cần ít nhất {item.max_students} chỗ"
    if issue is not None:
        return "SLOT_INVALID", issue.detail
    return "AVAILABLE", None


@router.get("/room-options")
def room_options(
    class_id: UUID, session_date: date, shift_code: Shift,
    purpose: Literal["regular", "makeup", "room_change"] = "regular",
    session_id: UUID | None = None,
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    """Read-only suggestions; every write API validates the slot again under lock."""
    if (purpose == "room_change") != (session_id is not None):
        raise HTTPException(status_code=422, detail="session_id chỉ dùng và bắt buộc khi purpose là room_change")
    item = find_class(db, class_id)
    session = None
    if purpose == "room_change":
        session = find_session(db, session_id)
        if (session.class_id, session.session_date, session.shift_code) != (item.id, session_date, shift_code):
            raise HTTPException(status_code=422, detail="Buổi học không khớp với lớp, ngày hoặc ca đã chọn")
    conditions = [
        ClassSession.session_date == session_date, ClassSession.shift_code == shift_code,
        ClassSession.status != "cancelled",
    ]
    if session is not None:
        conditions.append(ClassSession.id != session.id)
    occupied = db.execute(select(
        ClassSession.room_id, ClassSession.class_id, ClassSession.teacher_id, EnglishClass.name.label("class_name"),
    ).join(EnglishClass, EnglishClass.id == ClassSession.class_id).where(*conditions)).all()
    issue = room_option_slot_issue(db, item, session_date, shift_code, purpose, session, user.role, occupied)
    occupied_by = {row.room_id: row.class_name for row in occupied}
    rooms = db.scalars(select(Room).where(Room.deleted_at.is_(None)).order_by(Room.name)).all()
    items = []
    for room in rooms:
        reason_code, detail = room_option(room, item, occupied_by, session.room_id if session else None, issue)
        items.append({
            "room_id": room.id, "room_name": room.name, "capacity": room.capacity,
            "available": reason_code == "AVAILABLE", "reason_code": reason_code, "detail": detail,
        })
    return {
        "slot_valid": issue is None,
        "slot_detail": issue.detail if issue else None,
        "slot_reason_code": issue.reason_code if issue else None,
        "items": items,
    }


@router.post("/week", status_code=201)
def save_week(
    data: WeekPlan,
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    week_range(data.week_start)
    with schedule_write(db, "Lịch vừa được người khác cập nhật; hãy tải lại tuần và thử lại"):
        class_ids = sorted({row.class_id for row in data.items})
        classes = {}
        for class_id in class_ids:
            try:
                classes[class_id] = find_class(db, class_id, lock=True)
                first = next(row for row in data.items if row.class_id == class_id)
                require_schedulable_class(classes[class_id], first.session_date)
            except HTTPException as exc:
                position = next(index for index, row in enumerate(data.items, 1) if row.class_id == class_id)
                raise HTTPException(status_code=exc.status_code, detail=f"Buổi {position}: {exc.detail}") from exc
        assignments = {class_id: db.scalar(select(TeacherAssignment).where(
            TeacherAssignment.class_id == class_id, TeacherAssignment.status == "active",
        ).with_for_update(of=TeacherAssignment)) for class_id in class_ids}
        teacher_ids = sorted({row.teacher_id for row in assignments.values() if row is not None})
        for teacher_id in teacher_ids:
            lock_teacher(db, teacher_id)
        room_ids = sorted({row.room_id for row in data.items})
        rooms = {room_id: lock_room(db, room_id) for room_id in room_ids}
        seen_class, seen_teacher, seen_room = set(), set(), set()
        planned = Counter(row.class_id for row in data.items)
        for class_id in class_ids:
            try:
                check_session_quota(db, classes[class_id], planned[class_id])
            except HTTPException as exc:
                if exc.status_code != 409:
                    raise
                position = next(index for index, row in enumerate(data.items, 1) if row.class_id == class_id)
                raise HTTPException(status_code=409, detail=f"Buổi {position}: {exc.detail}") from exc
        created = []
        for position, candidate in enumerate(data.items, 1):
            item, assignment, room = classes[candidate.class_id], assignments[candidate.class_id], rooms[candidate.room_id]
            check_candidate(db, candidate, item, assignment, room, position)
            class_key = (candidate.class_id, candidate.session_date, candidate.shift_code)
            teacher_key = (assignment.teacher_id, candidate.session_date, candidate.shift_code)
            room_key = (candidate.room_id, candidate.session_date, candidate.shift_code)
            if class_key in seen_class or teacher_key in seen_teacher or room_key in seen_room:
                raise HTTPException(status_code=409, detail=f"Buổi {position}: trùng lớp, giáo viên hoặc phòng với buổi khác trong đợt")
            seen_class.add(class_key)
            seen_teacher.add(teacher_key)
            seen_room.add(room_key)
            session = new_scheduled_session(item, assignment, room, candidate.session_date, candidate.shift_code)
            db.add(session)
            # Flush identifies the failing item; the outer transaction still rolls back the entire batch.
            try:
                db.flush()
            except IntegrityError as exc:
                detail = unique_violation_message(exc, SLOT_CONFLICT_MESSAGES) or "Dữ liệu buổi học xung đột; hãy tải lại lịch"
                raise HTTPException(status_code=409, detail=f"Buổi {position}: {detail}") from exc
            created.append(session)
    return {"items": session_responses(db, created, user.role), "created": len(created)}


@router.post("/sessions/{session_id}/makeup", response_model=SessionResponse, status_code=201)
def create_makeup_session(
    session_id: UUID,
    data: SessionMakeup,
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    with schedule_write(db, "Buổi học bù vừa được người khác cập nhật; hãy tải lại lịch"):
        original = find_session(db, session_id)
        item = find_class(db, original.class_id, lock=True)
        require_schedulable_class(item, data.session_date)
        original = find_session(db, session_id, lock=True)
        if original.status != "cancelled":
            raise HTTPException(status_code=409, detail="Chỉ có thể xếp học bù cho buổi đã hủy")
        if db.scalar(select(ClassSession.id).where(ClassSession.makeup_for_session_id == original.id).limit(1)):
            raise HTTPException(status_code=409, detail="Buổi này đã có lịch thay thế; nếu buổi bù bị hủy, hãy xếp bù cho buổi bù đó")
        assignment = db.scalar(select(TeacherAssignment).where(
            TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active",
        ).with_for_update(of=TeacherAssignment))
        if assignment is not None:
            lock_teacher(db, assignment.teacher_id)
        room = lock_room(db, data.room_id)
        candidate = WeekSession(class_id=item.id, session_date=data.session_date, shift_code=data.shift_code, room_id=data.room_id)
        check_session_quota(db, item, 1)
        # Make-up sessions may leave the fixed timetable, but every other slot rule still applies.
        check_candidate(db, candidate, item, assignment, room, 1, regular=False)
        makeup = new_scheduled_session(
            item, assignment, room, data.session_date, data.shift_code, makeup_for_session_id=original.id,
        )
        db.add(makeup)
    return session_responses(db, [makeup], user.role)[0]
