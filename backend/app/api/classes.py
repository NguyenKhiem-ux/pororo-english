from datetime import date, datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.api.registration_common import OPEN_STATUSES, add_history, lock_course, registration_block_reasons
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.english_class import EnglishClass, ClassCodeCounter
from app.models.room_allocation import RoomAllocation
from app.models.teacher_assignment import TeacherAssignment
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest
from app.models.class_session import ClassSession
from app.models.user import User
from app.schemas.english_class import ClassCreate, ClassCreationCourseList, ClassListItem, ClassListResponse, ClassResponse, ClassStartCheck, ClassStatus, ClassUpdate, SessionTargetInput, ClassCancellation, ClassCancellationCheck
from app.services.scheduling_rules import apply_schedule_lock_timeout, current_time, lock_room, lock_teacher, next_teaching_start, planned_teaching_end, require_teacher_schedule_free
from app.schemas.learning_result_statistics import ClassCompletionCheck
from app.services.learning_result_statistics import class_completion_check, require_missing_final_confirmation
from app.services.session_lifecycle import LOCAL_TIMEZONE, require_teaching_complete, session_progress
from app.services.course_reservations import reject_pending_reservations


router = APIRouter(
    prefix="/admin/classes", tags=["Admin - Classes"],
    dependencies=[Depends(require_roles("admin"))],
)
staff_router = APIRouter(
    prefix="/staff/classes", tags=["Staff - Class Creation"],
    dependencies=[Depends(require_roles("admin", "consultant"))],
)


def find_class(db: Session, class_id: UUID, *, lock: bool = False) -> EnglishClass:
    statement = select(EnglishClass).where(EnglishClass.id == class_id)
    if lock:
        statement = statement.with_for_update(of=EnglishClass).execution_options(populate_existing=True)
    item = db.scalar(statement)
    if item is None:
        raise HTTPException(status_code=404, detail="Khong tim thay lop hoc")
    return item


def check_course(db: Session, course_id: UUID) -> Course:
    # Lock against concurrent course deactivation/deletion and refresh cached values.
    course = db.scalar(
        select(Course).where(Course.id == course_id)
        .with_for_update().execution_options(populate_existing=True)
    )
    if course is None:
        raise HTTPException(status_code=404, detail="Khong tim thay khoa hoc")
    if course.deleted_at is not None or course.status != "active":
        raise HTTPException(status_code=409, detail="Khoa hoc da xoa hoac ngung hoat dong")
    return course


def commit_class(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Du lieu lop hoc xung dot hoac dang duoc tham chieu") from exc
    except OperationalError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Khong the luu lop hoc luc nay, vui long thu lai") from exc


def class_start_requirements(db: Session, item: EnglishClass, minimum: int, active_enrollments: int, *, lock: bool):
    blockers = []
    if active_enrollments < minimum:
        blockers.append(f"Lớp chưa đủ sĩ số tối thiểu: hiện có {active_enrollments}/{minimum} học viên.")
    statement = select(TeacherAssignment.teacher_id, User.full_name).join(User, User.id == TeacherAssignment.teacher_id).where(
            TeacherAssignment.class_id == item.id,
            TeacherAssignment.status == "active", TeacherAssignment.cancelled_at.is_(None),
            TeacherAssignment.study_pattern == item.study_pattern,
            TeacherAssignment.shift_code == item.shift_code,
            User.role == "teacher", User.status == "active",
        ).limit(1)
    if lock:
        statement = statement.with_for_update(of=(TeacherAssignment, User))
    assignment = db.execute(statement).first()
    if assignment is None:
        blockers.append("Lớp chưa được phân công giáo viên hợp lệ.")
    return assignment, blockers


def check_class_start(db: Session, item: EnglishClass, minimum: int, active_enrollments: int) -> None:
    # Retain the core eligibility check used by the existing seed; it does not open a class.
    _, blockers = class_start_requirements(db, item, minimum, active_enrollments, lock=True)
    if blockers:
        raise HTTPException(status_code=409, detail=" ".join(blockers))


def class_start_check(
    db: Session, item: EnglishClass, minimum: int, active_enrollments: int, course: Course, *, lock: bool = False,
) -> ClassStartCheck:
    # A GET is advisory; the PUT repeats all checks under class/course/assignment/teacher locks.
    assignment, blockers = class_start_requirements(db, item, minimum, active_enrollments, lock=lock)
    at = current_time()
    if item.status != "pending":
        blockers.append("Chỉ lớp đang Chờ mở mới được khai giảng.")
    start, end = None, None
    if item.status == "pending":
        try:
            start = next_teaching_start(at, item.study_pattern)
            target = item.total_sessions_snapshot if item.total_sessions_snapshot is not None else course.total_sessions
            end = planned_teaching_end(start, course.duration_months, target)
        except (ValueError, OverflowError):
            blockers.append("Không thể xác định thời gian đào tạo; hãy kiểm tra thời lượng và chỉ tiêu của khóa học.")
        if start is not None and end is not None:
            count, first = db.execute(select(func.count(), func.min(ClassSession.session_date)).where(
                ClassSession.class_id == item.id, ClassSession.status != "cancelled",
                or_(ClassSession.session_date < start,
                    (ClassSession.makeup_for_session_id.is_(None) & (ClassSession.session_date > end))),
            )).one()
            if count:
                blockers.append(
                    f"Có {count} buổi học cũ không phù hợp khoảng giảng dạy mới, sớm nhất ngày {first:%d/%m/%Y}. "
                    "Hãy xử lý các buổi này trước khi khai giảng; hệ thống không tự dời hoặc hủy lịch."
                )
            if assignment is not None:
                try:
                    require_teacher_schedule_free(db, assignment.teacher_id, item, start, end)
                except HTTPException as exc:
                    if exc.status_code != 409:
                        raise
                    blockers.append(exc.detail)
    return ClassStartCheck(
        class_id=item.id, opening_date=at.astimezone(LOCAL_TIMEZONE).date(), teaching_start_date=start, expected_end_date=end,
        active_students=active_enrollments, min_students=minimum,
        teacher_id=assignment.teacher_id if assignment else None,
        teacher_name=assignment.full_name if assignment else None,
        can_start=not blockers, blockers=blockers,
    )


def requested_class_dates(
    item: EnglishClass, data: ClassUpdate, has_scheduled_session: bool,
) -> tuple[date | None, date | None]:
    """An omitted date keeps its stored value, while an explicit null asks to clear it."""
    start_date = data.start_date if "start_date" in data.model_fields_set else item.start_date
    end_date = data.end_date if "end_date" in data.model_fields_set else item.end_date
    clears_date = (item.start_date is not None and start_date is None) or (item.end_date is not None and end_date is None)
    if has_scheduled_session and clears_date:
        raise HTTPException(status_code=409, detail=(
            "Không thể xóa ngày bắt đầu hoặc ngày kết thúc khi lớp còn buổi đã xếp lịch. "
            "Hãy giữ khoảng ngày hoặc xử lý các buổi này trước"
        ))
    if (start_date is None) != (end_date is None):
        raise HTTPException(status_code=422, detail="Ngày bắt đầu và ngày kết thúc phải được nhập cùng nhau")
    if start_date is not None and start_date > end_date:
        raise HTTPException(status_code=422, detail="Ngày kết thúc phải từ ngày bắt đầu trở đi")
    return start_date, end_date


def require_sessions_within_dates(db: Session, item: EnglishClass, start_date: date | None, end_date: date | None) -> None:
    """Keep scheduled regular sessions in range without forcing older data to become valid."""
    if start_date is None or end_date is None:
        return
    days = db.scalars(select(ClassSession.session_date).where(
        ClassSession.class_id == item.id, ClassSession.status == "scheduled",
        ClassSession.makeup_for_session_id.is_(None),
    )).all()
    in_old_range = (lambda day: True) if item.start_date is None else (lambda day: item.start_date <= day <= item.end_date)
    left_outside = sorted(day for day in days if in_old_range(day) and not start_date <= day <= end_date)
    if left_outside:
        raise HTTPException(status_code=409, detail=(
            f"Khoảng ngày mới làm {len(left_outside)} buổi chính khóa đã xếp nằm ngoài thời gian của lớp, "
            f"sớm nhất là ngày {left_outside[0]:%d/%m/%Y}. Hãy xử lý các buổi này trước khi đổi ngày"
        ))


def require_rooms_fit_class(db: Session, item: EnglishClass, max_students: int) -> None:
    """Check real session rooms under lock so a concurrent capacity change cannot slip through."""
    room_ids = sorted(db.scalars(select(ClassSession.room_id).where(
        ClassSession.class_id == item.id, ClassSession.status == "scheduled",
    ).distinct()).all())
    too_small = [room for room in (lock_room(db, room_id) for room_id in room_ids) if room.capacity < max_students]
    if too_small:
        rooms = ", ".join(f"{room.name} ({room.capacity} chỗ)" for room in sorted(too_small, key=lambda room: room.name))
        raise HTTPException(status_code=409, detail=(
            f"Không thể tăng sĩ số lên {max_students}: phòng {rooms} của các buổi đã xếp không đủ chỗ. "
            "Hãy đổi phòng các buổi này trước"
        ))


@router.get("", response_model=ClassListResponse)
def list_classes(
    q: str = Query(default="", max_length=150),
    course_id: UUID | None = None,
    status: ClassStatus | None = None,
    sort_by: Literal["name", "created_at", "status"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = []
    if q.strip():
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(EnglishClass.name.ilike(f"%{search}%", escape="\\"))
    if course_id is not None:
        conditions.append(EnglishClass.course_id == course_id)
    if status is not None:
        conditions.append(EnglishClass.status == status)
    column = getattr(EnglishClass, sort_by)
    order = column.asc() if sort_order == "asc" else column.desc()
    items = db.scalars(
        select(EnglishClass).where(*conditions).order_by(order, EnglishClass.id)
        .offset(offset).limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(EnglishClass).where(*conditions))
    active_counts = dict(db.execute(select(Enrollment.class_id, func.count()).where(
        Enrollment.class_id.in_([item.id for item in items]), Enrollment.status == "active",
    ).group_by(Enrollment.class_id)).all()) if items else {}
    return {"items": [
        ClassListItem(**ClassResponse.model_validate(item).model_dump(), active_students=active_counts.get(item.id, 0))
        for item in items
    ], "total": total}


@router.get("/{class_id}", response_model=ClassResponse)
def get_class(class_id: UUID, db: Session = Depends(get_db)):
    return find_class(db, class_id)


@router.get("/{class_id}/completion-check", response_model=ClassCompletionCheck)
def check_class_completion(class_id: UUID, db: Session = Depends(get_db)):
    return class_completion_check(db, class_id)


@router.get("/{class_id}/start-check", response_model=ClassStartCheck)
def check_class_opening(class_id: UUID, db: Session = Depends(get_db)):
    item = find_class(db, class_id)
    active = db.scalar(select(func.count()).select_from(Enrollment).where(
        Enrollment.class_id == item.id, Enrollment.status == "active",
    )) or 0
    return class_start_check(db, item, item.min_students, active, item.course)


@router.patch("/{class_id}/session-target", response_model=ClassResponse)
def set_legacy_session_target(class_id: UUID, data: SessionTargetInput, db: Session = Depends(get_db)):
    item = find_class(db, class_id, lock=True)
    if item.status in ("completed", "cancelled") or item.total_sessions_snapshot is not None:
        raise HTTPException(status_code=409, detail="Chỉ lớp chưa có chỉ tiêu cố định mới được bổ sung")
    progress = session_progress(db, item)
    reserved = progress.completed_sessions + progress.unconfirmed_sessions + progress.scheduled_sessions
    if data.total_sessions < reserved:
        raise HTTPException(status_code=409, detail=f"Chỉ tiêu không thể thấp hơn {reserved} buổi hiện có")
    item.total_sessions_snapshot = data.total_sessions
    commit_class(db)
    db.refresh(item)
    return item


@staff_router.get("/course-options", response_model=ClassCreationCourseList)
def class_creation_courses(
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = (Course.deleted_at.is_(None), Course.status == "active")
    return {"items": db.scalars(select(Course).where(*conditions).order_by(Course.name, Course.id).offset(offset).limit(limit)).all(),
            "total": db.scalar(select(func.count()).select_from(Course).where(*conditions))}


@staff_router.post("", response_model=ClassResponse, status_code=201)
@router.post("", response_model=ClassResponse, status_code=201)
def create_class(data: ClassCreate, db: Session = Depends(get_db)):
    with database_write(db, "Mã lớp đã tồn tại hoặc dữ liệu lớp xung đột"):
        apply_schedule_lock_timeout(db)
        course = check_course(db, data.course_id)
        if not course.code or course.default_min_students is None or course.default_max_students is None:
            raise HTTPException(status_code=409, detail="Khóa học chưa có mã hoặc sĩ số mặc định. Vui lòng liên hệ Admin bổ sung cấu hình trước khi tạo lớp.")
        created = current_time().astimezone(LOCAL_TIMEZONE)
        month = created.date().replace(day=1)
        key = (course.id, data.study_pattern, data.shift_code, month)
        counter = db.get(ClassCodeCounter, key)
        if counter is None:
            counter = ClassCodeCounter(course_id=course.id, study_pattern=data.study_pattern,
                                       shift_code=data.shift_code, creation_month=month, last_value=1)
            db.add(counter)
        else:
            counter.last_value += 1
        prefix = f"{course.code}-{data.study_pattern}-C{1 if data.shift_code == 'evening_1' else 2}-{created:%m/%y}-"
        name = f"{prefix}{counter.last_value:02d}"
        # A legacy name may already occupy a generated code; preserve it and reserve the next number.
        while db.scalar(select(EnglishClass.id).where(EnglishClass.name == name).limit(1)):
            counter.last_value += 1
            name = f"{prefix}{counter.last_value:02d}"
        item = EnglishClass(**data.model_dump(), name=name, min_students=course.default_min_students,
                            max_students=course.default_max_students, created_at=created)
        db.add(item)
    db.refresh(item)
    return item


@router.put("/{class_id}", response_model=ClassResponse)
def update_class(
    class_id: UUID, data: ClassUpdate,
    action: Literal["start"] | None = Query(default=None),
    missing_final_scores_token: str | None = Query(default=None),
    user: User = Depends(require_roles("admin")), db: Session = Depends(get_db),
):
    try:
        apply_schedule_lock_timeout(db)
        return save_class_changes(db, class_id, data, action, user, missing_final_scores_token=missing_final_scores_token)
    except OperationalError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Khong the luu lop hoc luc nay, vui long thu lai") from exc


def save_class_changes(db: Session, class_id: UUID, data: ClassUpdate, action: str | None, user: User, *, missing_final_scores_token: str | None = None) -> EnglishClass:
    course_id = db.scalar(select(EnglishClass.course_id).where(EnglishClass.id == class_id))
    if course_id is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học")
    course = lock_course(db, course_id)
    item = find_class(db, class_id, lock=True)
    starting = item.status == "pending" and data.status == "ongoing"
    # An explicit start rejects duplicates; ordinary same-status PUT remains an information edit.
    if action == "start" and (item.status != "pending" or data.status != "ongoing"):
        raise HTTPException(status_code=409, detail="Chỉ lớp đang Chờ mở mới được khai giảng.")
    if item.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="Lớp đã kết thúc hoặc đã hủy, không được chỉnh sửa")
    if data.status == "cancelled":
        raise HTTPException(status_code=409, detail="Hãy dùng thao tác Hủy lớp và nhập lý do; không đổi trạng thái trực tiếp.")
    next_status = {"pending": "ongoing", "ongoing": "completed"}[item.status]
    if data.status not in (item.status, next_status):
        raise HTTPException(status_code=409, detail="Chi duoc chuyen pending -> ongoing -> completed")
    if any(
        getattr(item, field) != getattr(data, field)
        for field in ("course_id", "name", "study_pattern", "shift_code")
    ):
        raise HTTPException(status_code=409, detail="Không được thay đổi khóa học, mã lớp, lịch học hoặc ca học sau khi tạo.")
    scheduled_session = db.scalar(select(ClassSession.id).where(
        ClassSession.class_id == item.id, ClassSession.status == "scheduled",
    ).limit(1))
    new_start, new_end = (item.start_date, item.end_date) if starting else requested_class_dates(item, data, scheduled_session is not None)
    if scheduled_session and data.status == "completed":
        raise HTTPException(status_code=409, detail="Hay hoan thanh hoac huy cac buoi hoc da len lich truoc")
    active_enrollments = db.scalar(select(func.count()).select_from(Enrollment).where(
        Enrollment.class_id == item.id, Enrollment.status == "active",
    )) or 0
    if data.max_students < active_enrollments:
        raise HTTPException(status_code=409, detail=f"Sĩ số tối đa không thể thấp hơn {active_enrollments} học viên đang ghi danh")
    if starting:
        # Check every transition, including direct PUT requests without action=start.
        # Starting must satisfy the stored minimum as well as any increase submitted in this PUT.
        opening = class_start_check(db, item, max(item.min_students, data.min_students), active_enrollments, course, lock=True)
        if not opening.can_start:
            raise HTTPException(status_code=409, detail=" ".join(opening.blockers))
        new_start, new_end = opening.teaching_start_date, opening.expected_end_date
    elif item.status == "ongoing" and item.start_date is not None and new_start != item.start_date:
        raise HTTPException(status_code=409, detail="Ngày bắt đầu giảng dạy đã được xác định khi khai giảng, không được thay đổi.")
    if data.status == "completed":
        if item.status != "ongoing":
            raise HTTPException(status_code=409, detail="Chỉ lớp đang học mới được hoàn thành")
        completion = class_completion_check(db, item.id)
        require_teaching_complete(completion["class_summary"]["teaching"])
        require_missing_final_confirmation(completion, missing_final_scores_token)
        item.passing_score_snapshot = course.passing_score
        item.completed_by = user.id
        item.completed_at = datetime.now(timezone.utc)
        db.execute(update(TeacherAssignment).where(
            TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active",
        ).values(status="cancelled", cancelled_at=datetime.now(timezone.utc)))
    # Lock order after the class: course, teacher, then rooms.
    if not starting and (new_start, new_end) != (item.start_date, item.end_date):
        require_sessions_within_dates(db, item, new_start, new_end)
        teacher_id = db.scalar(select(TeacherAssignment.teacher_id).where(
            TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active",
        ).limit(1))
        if teacher_id is not None:
            lock_teacher(db, teacher_id)
            require_teacher_schedule_free(db, teacher_id, item, new_start, new_end)
    if data.max_students > item.max_students:
        require_rooms_fit_class(db, item, data.max_students)
    values = data.model_dump(exclude={"start_date", "end_date"})
    values.update(start_date=new_start, end_date=new_end)
    for field, value in values.items():
        setattr(item, field, value)
    commit_class(db)
    db.refresh(item)
    return item


@router.delete("/{class_id}", status_code=204)
def delete_class(class_id: UUID, db: Session = Depends(get_db)):
    find_class(db, class_id)
    raise HTTPException(status_code=409, detail="Không xóa vật lý lớp học. Hãy dùng thao tác Hủy lớp để giữ mã lớp và lịch sử.")


def cancellation_requests(class_id: UUID):
    return select(RegistrationRequest).where(or_(
        RegistrationRequest.id.in_(select(Enrollment.request_id).where(Enrollment.class_id == class_id, Enrollment.status == "active")),
        (RegistrationRequest.requested_class_id == class_id) & RegistrationRequest.status.in_(OPEN_STATUSES),
    ))


def class_cancellation_blockers(db: Session, item: EnglishClass) -> list[str]:
    blockers = []
    if item.status != "pending":
        blockers.append("Chỉ lớp chờ mở mới được hủy.")
    if db.scalar(select(ClassSession.id).where(ClassSession.class_id == item.id, ClassSession.status != "cancelled").limit(1)):
        blockers.append("Lớp chờ mở có buổi học từ dữ liệu cũ; cần kiểm tra lịch trước khi hủy, hệ thống không tự xử lý.")
    return blockers


@router.get("/{class_id}/cancellation-check", response_model=ClassCancellationCheck)
def check_class_cancellation(class_id: UUID, db: Session = Depends(get_db)):
    item = find_class(db, class_id)
    blockers = class_cancellation_blockers(db, item)
    statement = cancellation_requests(item.id).with_only_columns(RegistrationRequest.id)
    return {"class_id": item.id, "class_name": item.name,
            "active_students": db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.class_id == item.id, Enrollment.status == "active")) or 0,
            "affected_requests": db.scalar(select(func.count()).select_from(statement.subquery())) or 0,
            "course_active": item.course.status == "active" and item.course.deleted_at is None,
            "can_cancel": not blockers, "blockers": blockers}


@router.post("/{class_id}/cancel", response_model=ClassResponse)
def cancel_class(
    class_id: UUID, data: ClassCancellation, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db),
):
    with database_write(db, "Không thể hủy lớp do nhu cầu hoặc ghi danh xung đột; chưa thay đổi dữ liệu."):
        apply_schedule_lock_timeout(db)
        course_id = db.scalar(select(EnglishClass.course_id).where(EnglishClass.id == class_id))
        if course_id is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy lớp học")
        course = lock_course(db, course_id)
        statement = cancellation_requests(class_id)
        student_ids = db.scalars(statement.with_only_columns(RegistrationRequest.student_id).distinct()).all()
        db.scalars(select(User).where(User.id.in_(student_ids)).order_by(User.id).with_for_update(of=User)).all()
        item = find_class(db, class_id, lock=True)
        blockers = class_cancellation_blockers(db, item)
        if blockers:
            raise HTTPException(status_code=409, detail=" ".join(blockers))
        requests = db.scalars(statement.order_by(RegistrationRequest.id).with_for_update(of=RegistrationRequest)
                              .execution_options(populate_existing=True)).unique().all()
        enrollments = db.scalars(select(Enrollment).where(Enrollment.class_id == item.id, Enrollment.status == "active")
                                 .order_by(Enrollment.id).with_for_update(of=Enrollment).execution_options(populate_existing=True)).unique().all()
        by_request = {request.id: request for request in requests}
        if len({request.student_id for request in requests}) != len(requests) or any(
            enrollment.request_id not in by_request or by_request[enrollment.request_id].student_id != enrollment.student_id for enrollment in enrollments
        ):
            raise HTTPException(status_code=409, detail="Liên kết yêu cầu/ghi danh cũ không nhất quán; chưa hủy lớp hoặc thay đổi hồ sơ.")
        for request in requests:
            if request.course_id is None:
                if request.requested_class_id != item.id:
                    raise HTTPException(status_code=409, detail="Yêu cầu lớp cũ không khớp lớp ghi danh; cần kiểm tra hồ sơ trước khi hủy.")
                # The original legacy choice is this exact class; retain its stored course and schedule.
                request.course_id, request.study_pattern, request.shift_code = item.course_id, item.study_pattern, item.shift_code
            elif request.course_id != item.course_id:
                raise HTTPException(status_code=409, detail="Yêu cầu khác khóa học của lớp; dữ liệu cũ cần được kiểm tra.")
        at = datetime.now(timezone.utc)
        item.status, item.cancelled_by, item.cancelled_at, item.cancellation_reason = "cancelled", user.id, at, data.reason
        for enrollment in enrollments:
            enrollment.status, enrollment.cancelled_by, enrollment.cancelled_at = "cancelled", user.id, at
        reject_pending_reservations(db, [enrollment.id for enrollment in enrollments], user, "Lớp đã bị hủy trước khi duyệt bảo lưu. Lý do: " + data.reason)
        db.flush()
        active_course = course.status == "active" and course.deleted_at is None
        if active_course and registration_block_reasons(db, [request.student_id for request in requests], [request.id for request in requests]):
            raise HTTPException(status_code=409, detail="Có học viên còn nhu cầu hoặc ghi danh khác hiệu lực; không tự xử lý xung đột dữ liệu cũ.")
        for request in requests:
            status = "pending" if active_course else "cancelled"
            add_history(db, request, user, "class_cancelled", status, item.id, data.reason)
            request.status, request.requested_class_id = status, None
            request.reviewed_by, request.reviewed_at = user.id, at
        db.execute(update(TeacherAssignment).where(TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active")
                   .values(status="cancelled", cancelled_at=at))
        db.execute(update(RoomAllocation).where(RoomAllocation.class_id == item.id, RoomAllocation.status == "active")
                   .values(status="cancelled", cancelled_at=at))
    db.refresh(item)
    return item
