from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.api.registration_common import OPEN_STATUSES, add_history, enrollment_count, ensure_available, ensure_not_enrolled, find_request, registration_block_reason, registration_block_reasons, lock_course
from app.api.student_registrations import list_available_classes
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.models.course_reservation import CourseReservation
from app.models.learning_result import LearningResult
from app.services.course_reservations import reject_pending_reservations
from app.schemas.english_class import ClassListItem, ClassListResponse, ClassResponse, StudyPattern, ShiftCode
from app.schemas.registration import (
    DecisionNote, EnrollmentListResponse, EnrollmentResponse, RegistrationApproval,
    RegistrationClassListResponse, RegistrationRequestDetailResponse, RegistrationRequestListResponse, RegistrationRequestResponse,
    RequestStatus, ClassAssignment, DemandSummary, DemandPreferences, DemandCancellation,
)
from app.services.attendance_statistics import search_pattern
from app.services.scheduling_rules import apply_schedule_lock_timeout


router = APIRouter(prefix="/staff", tags=["Staff - Registrations"])
staff_roles = require_roles("admin", "consultant")


@router.get("/registration-classes", response_model=RegistrationClassListResponse)
def get_registration_classes(
    q: str = Query(default="", max_length=150),
    course_id: UUID | None = None, study_pattern: StudyPattern | None = None, shift_code: ShiftCode | None = None,
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    return list_available_classes(db, q, limit, offset, course_id=course_id, study_pattern=study_pattern, shift_code=shift_code)


@router.get("/registration-requests", response_model=RegistrationRequestListResponse)
def list_requests(
    q: str = Query(default="", max_length=150), status: RequestStatus | None = None,
    class_id: UUID | None = None, student_id: UUID | None = None,
    course_id: UUID | None = None, study_pattern: StudyPattern | None = None, shift_code: ShiftCode | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    conditions = []
    if status:
        conditions.append(RegistrationRequest.status == status)
    if class_id:
        conditions.append(or_(RegistrationRequest.requested_class_id == class_id, RegistrationRequest.proposed_class_id == class_id))
    if student_id:
        conditions.append(RegistrationRequest.student_id == student_id)
    for field, value in ((Course.id, course_id),
                         (func.coalesce(RegistrationRequest.study_pattern, EnglishClass.study_pattern), study_pattern),
                         (func.coalesce(RegistrationRequest.shift_code, EnglishClass.shift_code), shift_code)):
        if value is not None:
            conditions.append(field == value)
    if q.strip():
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{search}%"
        conditions.append(or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"), User.phone.ilike(pattern, escape="\\"), EnglishClass.name.ilike(pattern, escape="\\"), Course.name.ilike(pattern, escape="\\"), Course.code.ilike(pattern, escape="\\")))
    base = select(RegistrationRequest).join(User, User.id == RegistrationRequest.student_id).outerjoin(
        EnglishClass, EnglishClass.id == RegistrationRequest.requested_class_id,
    ).join(Course, Course.id == func.coalesce(RegistrationRequest.course_id, EnglishClass.course_id)).where(*conditions)
    order = RegistrationRequest.created_at.asc() if sort_order == "asc" else RegistrationRequest.created_at.desc()
    items = db.scalars(base.order_by(order, RegistrationRequest.id).offset(offset).limit(limit)).unique().all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {"items": items, "total": total}


@router.get("/registration-requests/demand-summary", response_model=DemandSummary)
def demand_summary(
    q: str = Query(default="", max_length=150), course_id: UUID | None = None,
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    conditions = [RegistrationRequest.course_id.is_not(None), RegistrationRequest.status == "pending",
                  RegistrationRequest.requested_class_id.is_(None)]
    if course_id is not None:
        conditions.append(RegistrationRequest.course_id == course_id)
    if q.strip():
        pattern = search_pattern(q)
        conditions.append(or_(*(field.ilike(pattern, escape="\\") for field in (
            User.full_name, User.email, User.phone, Course.name, Course.code,
        ))))
    count = func.count(RegistrationRequest.id)
    oldest = func.min(RegistrationRequest.created_at)
    groups = db.execute(select(
        Course.id.label("course_id"), Course.name.label("course_name"), Course.default_min_students,
        RegistrationRequest.study_pattern, RegistrationRequest.shift_code,
        count.label("waiting_students"), oldest.label("oldest_registration_at"),
        func.max(RegistrationRequest.created_at).label("newest_registration_at"),
    ).select_from(RegistrationRequest).join(Course, Course.id == RegistrationRequest.course_id)
        .join(User, User.id == RegistrationRequest.student_id).where(*conditions)
        .group_by(Course.id, Course.name, Course.default_min_students, RegistrationRequest.study_pattern, RegistrationRequest.shift_code)
        .order_by(count.desc(), oldest, Course.id, RegistrationRequest.study_pattern, RegistrationRequest.shift_code)).mappings().all()
    items = [{**row, "minimum_reached": row["waiting_students"] >= row["default_min_students"]
              if row["default_min_students"] is not None else None} for row in groups]
    # Include inactive/deleted courses for historical filtering; creation still uses the Phase 2 active-only API.
    courses = db.execute(select(Course.id, Course.name, Course.code, Course.default_min_students,
                                Course.default_max_students, Course.status).order_by(Course.name, Course.id)).mappings().all()
    return {"groups": items, "courses": courses, "total_waiting_students": sum(row["waiting_students"] for row in items),
            "total_groups": len(items), "groups_at_minimum": sum(row["minimum_reached"] is True for row in items)}


def require_pending_demand(request: RegistrationRequest):
    if request.course_id is None or request.status != "pending" or request.requested_class_id is not None:
        raise HTTPException(status_code=409, detail="Chỉ nhu cầu khóa học đang chờ xếp lớp mới được xử lý. Vui lòng tải lại danh sách.")


def lock_active_reservation(db: Session, reservation_id: UUID, request: RegistrationRequest):
    old = db.scalar(select(Enrollment).where(Enrollment.id == select(CourseReservation.original_enrollment_id).where(
        CourseReservation.id == reservation_id,
    ).scalar_subquery()).with_for_update(of=Enrollment).execution_options(populate_existing=True))
    row = db.scalar(select(CourseReservation).where(CourseReservation.id == reservation_id)
                    .with_for_update(of=CourseReservation).execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ bảo lưu")
    if row.status != "active" or (row.request_id, row.student_id, row.course_id) != (request.id, request.student_id, request.course_id) or request.status != "approved" or old is None or old.status != "cancelled" or (old.request_id, old.student_id, old.class_id) != (request.id, request.student_id, row.original_class_id) or request.requested_class_id != row.original_class_id:
        raise HTTPException(status_code=409, detail="Hồ sơ không còn đang bảo lưu hoặc liên kết ghi danh không nhất quán; hãy tải lại.")
    return row


def lock_pending_demand(db: Session, request_id: UUID, reservation_id: UUID | None = None) -> RegistrationRequest:
    apply_schedule_lock_timeout(db)
    initial = find_request(db, request_id)
    lock_course(db, initial.requested_course_id)
    db.scalar(select(User).where(User.id == initial.student_id).with_for_update(of=User))
    request = find_request(db, request_id, lock=True)
    if reservation_id is None:
        require_pending_demand(request)
    else:
        lock_active_reservation(db, reservation_id, request)
    if db.scalar(select(Enrollment.id).where(Enrollment.request_id == request.id, Enrollment.status == "active").limit(1)):
        raise HTTPException(status_code=409, detail="Yêu cầu đang có ghi danh active; không thể thay đổi hoặc hủy nhu cầu.")
    return request


@router.post("/registration-requests/assign", response_model=EnrollmentListResponse)
def assign_demands(
    data: ClassAssignment, db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    if len(set(data.request_ids)) != len(data.request_ids):
        raise HTTPException(status_code=422, detail="Danh sách yêu cầu không được trùng lặp.")
    if data.reservation_id is not None and len(data.request_ids) != 1:
        raise HTTPException(status_code=422, detail="Mỗi lượt học lại chỉ xử lý một hồ sơ bảo lưu.")
    with database_write(db, "Yêu cầu đã được xử lý hoặc học viên đã có ghi danh. Không ghi danh học viên nào trong lần này."):
        apply_schedule_lock_timeout(db)
        initial = db.execute(select(RegistrationRequest.id, RegistrationRequest.student_id).where(
            RegistrationRequest.id.in_(data.request_ids),
        )).all()
        if len(initial) != len(data.request_ids):
            raise HTTPException(status_code=404, detail="Có yêu cầu không tồn tại; không ghi danh học viên nào.")
        course_id = db.scalar(select(EnglishClass.course_id).where(EnglishClass.id == data.class_id))
        if course_id is None:
            raise HTTPException(status_code=404, detail="Lớp học không còn tồn tại.")
        course = lock_course(db, course_id)
        student_ids = sorted({row.student_id for row in initial})
        if len(student_ids) != len(data.request_ids):
            raise HTTPException(status_code=409, detail="Mỗi học viên chỉ được chọn một yêu cầu.")
        # Course, ordered students, class, ordered requests is shared with cancellation.
        students = db.scalars(select(User).where(User.id.in_(student_ids)).order_by(User.id)
                              .with_for_update(of=User).execution_options(populate_existing=True)).all()
        item = db.scalar(select(EnglishClass).where(EnglishClass.id == data.class_id)
                         .with_for_update(of=EnglishClass).execution_options(populate_existing=True))
        if item is None:
            raise HTTPException(status_code=404, detail="Lớp học không còn tồn tại.")
        if item.course_id != course.id or course.status != "active" or course.deleted_at is not None:
            raise HTTPException(status_code=409, detail="Khóa học đã ngừng hoạt động hoặc bị xóa; không thể ghi danh.")
        requests = db.scalars(select(RegistrationRequest).where(RegistrationRequest.id.in_(data.request_ids))
                             .order_by(RegistrationRequest.id).with_for_update(of=RegistrationRequest)
                             .execution_options(populate_existing=True)).unique().all()
        if any(student.role != "student" or student.status != "active" for student in students):
            raise HTTPException(status_code=409, detail="Có tài khoản học viên không còn hoạt động; không ghi danh học viên nào.")
        reservation = lock_active_reservation(db, data.reservation_id, requests[0]) if data.reservation_id else None
        for request in requests:
            if reservation is None:
                require_pending_demand(request)
            if request.student_id not in student_ids or (request.course_id, request.study_pattern, request.shift_code) != (item.course_id, item.study_pattern, item.shift_code):
                raise HTTPException(status_code=409, detail="Các yêu cầu phải cùng khóa học, lịch và ca với lớp được chọn.")
        if db.scalar(select(Enrollment.id).where(Enrollment.request_id.in_(data.request_ids), Enrollment.status == "active").limit(1)):
            raise HTTPException(status_code=409, detail="Có yêu cầu đang có ghi danh active; không ghi danh học viên nào.")
        reasons = registration_block_reasons(db, student_ids, data.request_ids, exclude_reservation_id=reservation.id if reservation else None)
        if reasons:
            raise HTTPException(status_code=409, detail="Có học viên đang có nhu cầu hoặc ghi danh khác còn hiệu lực. Không ghi danh học viên nào; hãy kiểm tra lại danh sách.")
        active = ensure_available(db, item)
        if active + len(requests) > item.max_students:
            raise HTTPException(status_code=409, detail=f"Lớp chỉ còn {item.max_students - active} chỗ, đã chọn {len(requests)} học viên. Không ghi danh học viên nào.")
        if db.scalar(select(LearningResult.id).where(LearningResult.class_id == item.id, LearningResult.student_id.in_(student_ids)).limit(1)):
            raise HTTPException(status_code=409, detail="Lớp chờ mở đã có kết quả học tập của học viên từ dữ liệu cũ; không thể ghi đè lịch sử để học lại từ đầu.")
        enrollments = []
        at = datetime.now(timezone.utc)
        for request in requests:
            enrollment = Enrollment(request_id=request.id, student_id=request.student_id, class_id=item.id, status="active")
            db.add(enrollment)
            enrollments.append(enrollment)
            add_history(db, request, staff, "reservation_resumed" if reservation else "assign", "approved", item.id)
            request.requested_class_id = item.id
            request.status = "approved"
            request.reviewed_by, request.reviewed_at = staff.id, at
        db.flush()
        if reservation is not None:
            reservation.status, reservation.new_enrollment_id = "resumed", enrollments[0].id
            reservation.resumed_by, reservation.resumed_at = staff.id, at
        enrollment_ids = [enrollment.id for enrollment in enrollments]
    items = db.scalars(select(Enrollment).where(Enrollment.id.in_(enrollment_ids)).order_by(Enrollment.id)).unique().all()
    return {"items": items, "total": len(items)}


@router.patch("/registration-requests/{request_id}/preferences", response_model=RegistrationRequestResponse)
def adjust_preferences(
    request_id: UUID, data: DemandPreferences, db: Session = Depends(get_db), staff: User = Depends(staff_roles),
    reservation_id: UUID | None = None,
):
    with database_write(db, "Yêu cầu đã được xử lý; vui lòng tải lại"):
        request = lock_pending_demand(db, request_id, reservation_id)
        if (request.study_pattern, request.shift_code) == (data.study_pattern, data.shift_code):
            raise HTTPException(status_code=409, detail="Nguyện vọng chưa thay đổi.")
        add_history(db, request, staff, "adjust_preferences", request.status, note=data.note,
                    old_study_pattern=request.study_pattern, new_study_pattern=data.study_pattern,
                    old_shift_code=request.shift_code, new_shift_code=data.shift_code)
        request.study_pattern, request.shift_code = data.study_pattern, data.shift_code
    db.refresh(request)
    return request


@router.post("/registration-requests/{request_id}/cancel", response_model=RegistrationRequestResponse)
def cancel_demand(
    request_id: UUID, data: DemandCancellation, db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    with database_write(db, "Yêu cầu đã được xử lý; vui lòng tải lại"):
        request = lock_pending_demand(db, request_id)
        add_history(db, request, staff, "cancel", "cancelled", note=data.note)
        request.status, request.reviewed_by, request.reviewed_at = "cancelled", staff.id, datetime.now(timezone.utc)
    db.refresh(request)
    return request


@router.get("/registration-requests/{request_id}", response_model=RegistrationRequestDetailResponse)
def get_request(
    request_id: UUID, db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    request = find_request(db, request_id)
    item = request.requested_class
    teacher = db.scalar(select(TeacherAssignment).join(User, User.id == TeacherAssignment.teacher_id).where(
        TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active",
        TeacherAssignment.cancelled_at.is_(None), TeacherAssignment.study_pattern == item.study_pattern,
        TeacherAssignment.shift_code == item.shift_code, User.role == "teacher", User.status == "active",
    ).limit(1)) if item else None
    enrollment = db.scalar(select(Enrollment).where(Enrollment.request_id == request.id).order_by(
        case((Enrollment.status == "active", 0), else_=1), Enrollment.enrolled_at.desc(), Enrollment.id.desc(),
    ).limit(1))
    return {
        **RegistrationRequestResponse.model_validate(request).model_dump(),
        "requested_class": ClassListItem(
            **ClassResponse.model_validate(item).model_dump(), active_students=enrollment_count(db, item.id),
        ) if item else None,
        "teacher_name": teacher.teacher_name if teacher else None,
        "enrollment": enrollment,
    }


@router.post("/registration-requests/{request_id}/propose", response_model=RegistrationRequestResponse)
def propose_class(
    request_id: UUID, staff: User = Depends(staff_roles),
):
    raise HTTPException(status_code=410, detail="Chức năng đề xuất lớp thay thế hiện đang tạm ngừng.")


@router.post("/registration-requests/{request_id}/approve", response_model=EnrollmentResponse)
def approve_request(
    request_id: UUID, data: RegistrationApproval | None = None,
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    initial = find_request(db, request_id)
    if initial.course_id is not None or initial.requested_class_id is None:
        raise HTTPException(status_code=409, detail="Yêu cầu khóa học cần được xếp lớp trước khi ghi danh.")
    if initial.status != "pending":
        raise HTTPException(status_code=409, detail="Chỉ yêu cầu đang Chờ xét duyệt mới được phê duyệt ghi danh.")
    target_id = initial.requested_class_id
    with database_write(db, "Yêu cầu đã được xử lý hoặc học viên đã ghi danh lớp này"):
        course = lock_course(db, initial.requested_course_id)
        if course.status != "active" or course.deleted_at is not None:
            raise HTTPException(status_code=409, detail="Khóa học đã ngừng hoạt động hoặc bị xóa; không thể ghi danh.")
        db.scalar(select(User).where(User.id == initial.student_id).with_for_update(of=User))
        item = db.scalar(select(EnglishClass).where(EnglishClass.id == target_id).with_for_update(
            of=EnglishClass,
        ).execution_options(populate_existing=True))
        if item is None:
            raise HTTPException(status_code=404, detail="Lớp học không còn tồn tại")
        request = find_request(db, request_id, lock=True)
        if request.status != "pending" or request.requested_class_id != target_id:
            raise HTTPException(status_code=409, detail="Yêu cầu đã thay đổi, vui lòng tải lại")
        ensure_available(db, item)
        reason = registration_block_reason(db, request.student_id, exclude_request_id=request.id)
        if reason:
            raise HTTPException(status_code=409, detail=reason)
        ensure_not_enrolled(db, request.student_id, item.id)
        enrollment = Enrollment(
            request_id=request.id, student_id=request.student_id, class_id=item.id, status="active",
        )
        db.add(enrollment)
        add_history(db, request, staff, "approve", "approved", item.id)
        request.status = "approved"
        request.reviewed_by = staff.id
        request.reviewed_at = datetime.now(timezone.utc)
    db.refresh(enrollment)
    return enrollment


@router.post("/registration-requests/{request_id}/reject", response_model=RegistrationRequestResponse)
def reject_request(
    request_id: UUID, data: DecisionNote | None = None,
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    with database_write(db, "Yêu cầu đã được xử lý"):
        initial = find_request(db, request_id)
        if initial.course_id is not None:
            request = lock_pending_demand(db, request_id)
            if data is None or not data.note:
                raise HTTPException(status_code=422, detail="Vui lòng nhập lý do từ chối nhu cầu.")
        else:
            request = find_request(db, request_id, lock=True)
        if request.status not in OPEN_STATUSES:
            raise HTTPException(status_code=409, detail="Yêu cầu không còn mở")
        add_history(db, request, staff, "reject", "rejected", request.proposed_class_id or request.requested_class_id, data.note if data else None)
        request.status = "rejected"
        request.reviewed_by = staff.id
        request.reviewed_at = datetime.now(timezone.utc)
    db.refresh(request)
    return request


@router.get("/enrollment-classes", response_model=ClassListResponse)
def enrollment_class_options(
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    conditions = or_(EnglishClass.status.in_(("pending", "ongoing")), select(Enrollment.id).where(
        Enrollment.class_id == EnglishClass.id,
    ).exists())
    items = db.scalars(select(EnglishClass).where(conditions).order_by(EnglishClass.name, EnglishClass.id).limit(limit).offset(offset)).all()
    counts = dict(db.execute(select(Enrollment.class_id, func.count()).where(
        Enrollment.class_id.in_([item.id for item in items]), Enrollment.status == "active",
    ).group_by(Enrollment.class_id)).all()) if items else {}
    return {"items": [ClassListItem(**ClassResponse.model_validate(item).model_dump(), active_students=counts.get(item.id, 0)) for item in items],
            "total": db.scalar(select(func.count()).select_from(EnglishClass).where(conditions)) or 0}


@router.get("/enrollments", response_model=EnrollmentListResponse)
def list_enrollments(
    q: str = Query(default="", max_length=150), class_id: UUID | None = None,
    student_id: UUID | None = None, status: str | None = Query(default=None, pattern="^(active|cancelled)$"),
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    conditions = []
    for field, value in (("class_id", class_id), ("student_id", student_id), ("status", status)):
        if value is not None:
            conditions.append(getattr(Enrollment, field) == value)
    if q.strip():
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{search}%"
        conditions.append(or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"), EnglishClass.name.ilike(pattern, escape="\\")))
    base = select(Enrollment).join(User, User.id == Enrollment.student_id).join(EnglishClass, EnglishClass.id == Enrollment.class_id).where(*conditions)
    items = db.scalars(base.order_by(Enrollment.enrolled_at.desc(), Enrollment.id).offset(offset).limit(limit)).unique().all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {"items": items, "total": total}


@router.post("/enrollments/{enrollment_id}/cancel", response_model=EnrollmentResponse)
def cancel_enrollment(
    enrollment_id: UUID, db: Session = Depends(get_db), staff: User = Depends(staff_roles),
):
    initial = db.get(Enrollment, enrollment_id)
    if initial is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ghi danh")
    with database_write(db, "Ghi danh đã được hủy"):
        apply_schedule_lock_timeout(db)
        lock_course(db, initial.english_class.course_id)
        db.scalar(select(User).where(User.id == initial.student_id).with_for_update(of=User))
        db.scalar(select(EnglishClass).where(EnglishClass.id == initial.class_id).with_for_update(of=EnglishClass))
        find_request(db, initial.request_id, lock=True)
        enrollment = db.scalar(select(Enrollment).where(Enrollment.id == enrollment_id).with_for_update(of=Enrollment).execution_options(populate_existing=True))
        if enrollment.status != "active":
            raise HTTPException(status_code=409, detail="Ghi danh đã được hủy")
        enrollment.status = "cancelled"
        enrollment.cancelled_by = staff.id
        enrollment.cancelled_at = datetime.now(timezone.utc)
        reject_pending_reservations(db, [enrollment.id], staff, "Ghi danh đã được hủy trước khi duyệt bảo lưu.")
    db.refresh(enrollment)
    return enrollment
