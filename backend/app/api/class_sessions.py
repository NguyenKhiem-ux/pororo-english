from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.database import get_db
from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.attendance import Attendance
from app.models.enrollment import Enrollment
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.class_session import (
    RoomChangeListResponse,
    SessionCreate,
    SessionGenerate,
    SessionGenerateResponse,
    SessionListResponse,
    SessionResponse,
    SessionRoomChange,
    SessionStatus,
    SessionStatusUpdate,
    SessionCancellation,
)
from app.services.scheduling_rules import (
    SlotRejected, cancellation_issue, current_time, lock_room,
    require_room_change_allowed, schedule_write, session_responses, slot_has_started,
)
from app.services.session_lifecycle import (
    require_consistent_attendance, session_end_utc, session_start_utc,
)


view_router = APIRouter(prefix="/class-sessions", tags=["Class Sessions"])
admin_router = APIRouter(
    prefix="/admin/class-sessions",
    tags=["Admin - Class Sessions"],
    dependencies=[Depends(require_roles("admin"))],
)

CONFLICT = "Buoi hoc trung lich lop, giao vien hoac phong"
ROOM_CHANGED_DETAIL = "Phòng của buổi học vừa được thay đổi; hãy tải lại lịch và thử lại"


def find_session(db: Session, session_id: UUID, *, lock: bool = False) -> ClassSession:
    statement = select(ClassSession).where(ClassSession.id == session_id)
    if lock:
        statement = statement.with_for_update(of=ClassSession).execution_options(populate_existing=True)
    item = db.scalar(statement)
    if item is None:
        raise HTTPException(status_code=404, detail="Khong tim thay buoi hoc")
    return item


def ensure_visible(db: Session, item: ClassSession, user: User) -> None:
    if user.role in ("admin", "consultant") or (user.role == "teacher" and item.teacher_id == user.id):
        return
    if user.role == "student" and db.scalar(select(Enrollment.id).where(
        Enrollment.student_id == user.id,
        Enrollment.class_id == item.class_id,
        Enrollment.status == "active",
    ).limit(1)):
        return
    raise HTTPException(status_code=403, detail="Ban khong co quyen xem buoi hoc nay")


@view_router.get("", response_model=SessionListResponse)
def list_sessions(
    class_id: UUID | None = None,
    teacher_id: UUID | None = None,
    student_id: UUID | None = None,
    status: SessionStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("admin", "consultant", "teacher", "student")),
    db: Session = Depends(get_db),
):
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="Khoang ngay khong hop le")
    conditions = []
    if class_id is not None:
        conditions.append(ClassSession.class_id == class_id)
    if status is not None:
        conditions.append(ClassSession.status == status)
    if date_from is not None:
        conditions.append(ClassSession.session_date >= date_from)
    if date_to is not None:
        conditions.append(ClassSession.session_date <= date_to)

    if current_user.role in ("admin", "consultant"):
        if teacher_id is not None:
            conditions.append(ClassSession.teacher_id == teacher_id)
        if student_id is not None:
            conditions.append(select(Enrollment.id).where(
                Enrollment.student_id == student_id,
                Enrollment.class_id == ClassSession.class_id,
                Enrollment.status == "active",
            ).exists())
    elif current_user.role == "teacher":
        if student_id is not None or (teacher_id is not None and teacher_id != current_user.id):
            raise HTTPException(status_code=403, detail="Khong duoc xem lich cua nguoi khac")
        conditions.append(ClassSession.teacher_id == current_user.id)
    else:
        if teacher_id is not None or (student_id is not None and student_id != current_user.id):
            raise HTTPException(status_code=403, detail="Khong duoc xem lich cua nguoi khac")
        conditions.append(select(Enrollment.id).where(
            Enrollment.student_id == current_user.id,
            Enrollment.class_id == ClassSession.class_id,
            Enrollment.status == "active",
        ).exists())

    base = select(ClassSession).where(*conditions)
    items = db.scalars(base.order_by(ClassSession.session_date, ClassSession.start_time, ClassSession.id).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {"items": session_responses(db, items, current_user.role), "total": total}


@view_router.get("/{session_id}", response_model=SessionResponse)
def get_session(
    session_id: UUID,
    current_user: User = Depends(require_roles("admin", "consultant", "teacher", "student")),
    db: Session = Depends(get_db),
):
    item = find_session(db, session_id)
    ensure_visible(db, item, current_user)
    return session_responses(db, [item], current_user.role)[0]


# Keep the old URLs explicit and read-only rather than silently selecting a historical room.
@admin_router.post("", response_model=SessionResponse, status_code=201, deprecated=True)
def create_session(data: SessionCreate, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail="API cũ đã ngừng ghi; hãy chọn phòng từng buổi qua POST /scheduling/week")


@admin_router.post("/generate", response_model=SessionGenerateResponse, status_code=201, deprecated=True)
def generate_sessions(data: SessionGenerate, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail="Đã ngừng tự sinh lịch; hãy chọn các buổi cần lưu qua POST /scheduling/week")


@admin_router.patch("/{session_id}/status", response_model=SessionResponse)
def update_session_status(
    session_id: UUID, data: SessionStatusUpdate,
    user: User = Depends(require_roles("admin")), db: Session = Depends(get_db),
):
    with schedule_write(db, "Khong the chuyen trang thai buoi hoc luc nay"):
        current = find_session(db, session_id)
        find_class(db, current.class_id, lock=True)
        item = find_session(db, session_id, lock=True)
        if data.status == "cancelled":
            cancel_session(db, item, user, data.reason, confirm_not_held=data.confirm_not_held)
        else:
            confirm_session(db, item, user, exception_reason=data.reason)
    db.refresh(item)
    return session_responses(db, [item], user.role)[0]


def cancel_session(db: Session, item: ClassSession, actor: User, reason: str, *, confirm_not_held: bool = False) -> None:
    at = current_time()
    has_attendance = bool(db.scalar(select(Attendance.id).where(Attendance.session_id == item.id).limit(1)))
    issue = cancellation_issue(item, actor.role, has_attendance, at)
    if issue:
        raise HTTPException(status_code=409, detail=issue)
    after_start = at >= session_start_utc(item)
    if after_start and not confirm_not_held:
        raise HTTPException(status_code=409, detail="Phải xác nhận buổi học thực tế chưa diễn ra trước khi hủy sau giờ bắt đầu")
    item.status = "cancelled"
    item.cancellation_reason = reason
    # Existing audit column records the explicit attestation without altering any attendance.
    item.cancellation_exception_reason = (
        ("Hủy ngoại lệ sau giờ kết thúc" if at >= session_end_utc(item) else "Hủy khẩn cấp trong giờ học")
        + "; người thực hiện xác nhận buổi học thực tế chưa diễn ra."
    ) if after_start else None
    item.cancelled_by = actor.id
    item.cancelled_at = at


def ensure_confirmable(db: Session, item: ClassSession, *, exception_reason: str | None = None) -> None:
    if item.english_class.status == "pending":
        raise HTTPException(status_code=409, detail="Lớp vẫn Chờ mở, chưa được xác nhận giảng dạy")
    if item.status == "cancelled" or item.confirmed_at is not None or (item.status == "completed" and exception_reason is None):
        raise HTTPException(status_code=409, detail="Buổi đã hủy hoặc đã được xác nhận")
    if item.status not in ("scheduled", "completed"):
        raise HTTPException(status_code=409, detail="Trạng thái buổi không hợp lệ")
    if datetime.now(timezone.utc) < session_end_utc(item):
        raise HTTPException(status_code=409, detail="Chưa đến giờ kết thúc buổi học")
    require_consistent_attendance(db, item)


def ensure_teacher_confirmation(db: Session, item: ClassSession, user: User, *, lock: bool = False) -> None:
    statement = select(TeacherAssignment).where(
        TeacherAssignment.id == item.teacher_assignment_id,
        TeacherAssignment.teacher_id == user.id,
        TeacherAssignment.class_id == item.class_id,
        TeacherAssignment.status == "active",
    )
    if lock:
        statement = statement.with_for_update(of=TeacherAssignment).execution_options(populate_existing=True)
    if item.teacher_id != user.id or db.scalar(statement) is None:
        raise HTTPException(status_code=403, detail="Giáo viên không phụ trách buổi học này")
    if item.english_class.status != "ongoing":
        raise HTTPException(status_code=409, detail="Lớp chưa ở trạng thái đang học")


def confirm_session(db: Session, item: ClassSession, actor: User | None, *, exception_reason: str | None = None) -> None:
    ensure_confirmable(db, item, exception_reason=exception_reason)
    item.status = "completed"
    item.confirmed_by = actor.id if actor is not None else None
    item.confirmed_at = datetime.now(timezone.utc)
    item.confirmation_exception_reason = exception_reason


def require_target_room(item: ClassSession, room: Room | None) -> None:
    if room is None or room.deleted_at is not None or room.status != "active":
        raise SlotRejected("ROOM_UNAVAILABLE", "Phòng không hoạt động hoặc không tồn tại")
    if room.capacity < item.english_class.max_students:
        raise SlotRejected("ROOM_TOO_SMALL", f"Phòng {room.name} không đủ {item.english_class.max_students} chỗ")


def require_room_free(db: Session, item: ClassSession, room: Room) -> None:
    other = db.scalar(select(ClassSession).where(
        ClassSession.id != item.id, ClassSession.room_id == room.id,
        ClassSession.session_date == item.session_date, ClassSession.shift_code == item.shift_code,
        ClassSession.status != "cancelled",
    ).limit(1))
    if other is not None:
        raise SlotRejected("ROOM_OCCUPIED", f"Phòng {room.name} đã được lớp {other.class_name} sử dụng vào ngày và ca này")


def change_session_room(db: Session, session_id: UUID, data: SessionRoomChange, actor: User) -> ClassSession:
    with schedule_write(db, ROOM_CHANGED_DETAIL):
        current = find_session(db, session_id)
        find_class(db, current.class_id, lock=True)
        item = find_session(db, session_id, lock=True)
        require_room_change_allowed(db, item, actor.role)
        if item.room_id != data.expected_room_id:
            raise HTTPException(status_code=409, detail=ROOM_CHANGED_DETAIL)
        if data.room_id == item.room_id:
            raise HTTPException(status_code=422, detail="Phòng mới phải khác phòng hiện tại")
        # The history row references both rooms, so both are locked in one global order.
        rooms = {room_id: lock_room(db, room_id) for room_id in sorted((item.room_id, data.room_id))}
        target = rooms[data.room_id]
        require_target_room(item, target)
        require_room_free(db, item, target)
        db.add(ClassSessionRoomChange(
            session_id=item.id, old_room_id=item.room_id, new_room_id=target.id, changed_by=actor.id,
            changed_at=datetime.now(timezone.utc), reason=data.reason,
            is_exception=slot_has_started(item.session_date, item.shift_code),
        ))
        item.room_id = target.id
    db.refresh(item)
    return session_responses(db, [item], actor.role)[0]


@view_router.patch("/{session_id}/room", response_model=SessionResponse)
def consultant_change_session_room(
    session_id: UUID, data: SessionRoomChange,
    user: User = Depends(require_roles("admin", "consultant")), db: Session = Depends(get_db),
):
    return change_session_room(db, session_id, data, user)


@admin_router.patch("/{session_id}/room", response_model=SessionResponse)
def admin_change_session_room(
    session_id: UUID, data: SessionRoomChange,
    user: User = Depends(require_roles("admin")), db: Session = Depends(get_db),
):
    return change_session_room(db, session_id, data, user)


@view_router.get("/{session_id}/room-changes", response_model=RoomChangeListResponse)
def list_session_room_changes(
    session_id: UUID,
    user: User = Depends(require_roles("admin", "consultant")), db: Session = Depends(get_db),
):
    find_session(db, session_id)
    items = db.scalars(select(ClassSessionRoomChange).where(ClassSessionRoomChange.session_id == session_id).order_by(
        ClassSessionRoomChange.changed_at.desc(), ClassSessionRoomChange.id.desc(),
    )).unique().all()
    return {"items": items, "total": len(items)}


@view_router.post("/{session_id}/cancel", response_model=SessionResponse)
def consultant_cancel_session(
    session_id: UUID,
    data: SessionCancellation,
    user: User = Depends(require_roles("admin", "consultant")),
    db: Session = Depends(get_db),
):
    with schedule_write(db, "Không thể hủy buổi học lúc này"):
        current = find_session(db, session_id)
        find_class(db, current.class_id, lock=True)
        item = find_session(db, session_id, lock=True)
        cancel_session(db, item, user, data.reason, confirm_not_held=data.confirm_not_held)
    db.refresh(item)
    return session_responses(db, [item], user.role)[0]


@view_router.post("/{session_id}/confirm", response_model=SessionResponse)
def teacher_confirm_session(
    session_id: UUID,
    user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    with schedule_write(db, "Không thể xác nhận buổi học lúc này"):
        current = find_session(db, session_id)
        find_class(db, current.class_id, lock=True)
        item = find_session(db, session_id, lock=True)
        ensure_teacher_confirmation(db, item, user, lock=True)
        confirm_session(db, item, user)
    db.refresh(item)
    return session_responses(db, [item], user.role)[0]
