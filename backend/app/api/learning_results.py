from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.learning_result import LearningResult, evaluate_course_outcome
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.services.scheduling_rules import apply_schedule_lock_timeout
from app.services.session_lifecycle import class_teaching_completion, require_teaching_complete
from app.schemas.learning_result import (
    EDITABLE_FIELDS,
    LearningResultBatch,
    LearningResultBatchResponse,
    LearningResultListResponse,
    LearningResultPatch,
    ManagedLearningResultResponse,
    LearningResultRosterResponse,
)


router = APIRouter(tags=["Learning Results"])
CONFLICT = "Ket qua hoc tap bi trung hoac xung dot"


def teacher_assignment_statement(teacher_id: UUID):
    return select(TeacherAssignment.id).join(EnglishClass, EnglishClass.id == TeacherAssignment.class_id).where(
        TeacherAssignment.teacher_id == teacher_id,
        TeacherAssignment.status == "active",
        TeacherAssignment.cancelled_at.is_(None),
        TeacherAssignment.study_pattern == EnglishClass.study_pattern,
        TeacherAssignment.shift_code == EnglishClass.shift_code,
    )


def ensure_class_manager(db: Session, class_id: UUID, user: User, *, lock: bool = False) -> None:
    if user.role == "admin":
        return
    statement = teacher_assignment_statement(user.id).where(TeacherAssignment.class_id == class_id)
    if lock:
        statement = statement.with_for_update(of=TeacherAssignment)
    if db.scalar(statement.limit(1)) is None:
        raise HTTPException(status_code=403, detail="Giao vien khong co phan cong dang hieu luc cho lop nay")


def active_enrollment(db: Session, class_id: UUID, student_id: UUID, *, lock: bool = False) -> Enrollment | None:
    statement = select(Enrollment).where(
        Enrollment.class_id == class_id,
        Enrollment.student_id == student_id,
        Enrollment.status == "active",
        Enrollment.cancelled_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update(of=Enrollment).execution_options(populate_existing=True)
    return db.scalar(statement.limit(1))


def save_result(
    db: Session,
    english_class: EnglishClass,
    student_id: UUID,
    data: LearningResultPatch,
    actor: User,
    teaching: dict | None = None,
) -> LearningResult:
    class_id = english_class.id
    if actor.role != "teacher":
        raise HTTPException(status_code=403, detail="Chỉ giáo viên phụ trách được nhập điểm và nhận xét")
    if english_class.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="Lớp đã kết thúc hoặc đã hủy; không được nhập hoặc sửa điểm và nhận xét")
    student = db.get(User, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Khong tim thay hoc vien")
    if student.role != "student":
        raise HTTPException(status_code=409, detail="Tai khoan khong phai hoc vien")
    result = db.scalar(select(LearningResult).where(
        LearningResult.class_id == class_id,
        LearningResult.student_id == student_id,
    ).with_for_update(of=LearningResult).execution_options(populate_existing=True))
    enrollment = active_enrollment(db, class_id, student_id, lock=True)
    if enrollment is None:
        raise HTTPException(status_code=409, detail="Hoc vien khong co ghi danh active trong lop")
    stored_final = result.final_score if result is not None else None
    next_final = data.final_score if "final_score" in data.model_fields_set else stored_final
    if data.missing_final_reason is not None and next_final is not None:
        raise HTTPException(status_code=409, detail="Chỉ lưu lý do thiếu điểm khi học viên chưa có điểm cuối kỳ.")
    if "final_score" in data.model_fields_set and data.final_score != stored_final:
        if english_class.status != "ongoing":
            raise HTTPException(status_code=409, detail="Chỉ lớp đang học và hoàn thành giảng dạy mới được nhập điểm cuối kỳ")
        require_teaching_complete(teaching if teaching is not None else class_teaching_completion(db, english_class))
    if result is None:
        result = LearningResult(class_id=class_id, student_id=student_id, updated_by=actor.id)
        db.add(result)
    for field in EDITABLE_FIELDS & data.model_fields_set:
        setattr(result, field, getattr(data, field))
    if next_final is not None:
        result.missing_final_reason = None
    result.updated_by = actor.id
    return result


@router.get("/classes/{class_id}/learning-results", response_model=LearningResultRosterResponse)
def class_learning_results(
    class_id: UUID,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    item = find_class(db, class_id)
    ensure_class_manager(db, class_id, user)
    enrollments = db.scalars(select(Enrollment).join(User, User.id == Enrollment.student_id).where(
        Enrollment.class_id == class_id,
    ).order_by(User.full_name, Enrollment.enrolled_at.desc())).unique().all()
    enrollment_by_student = {}
    for enrollment in enrollments:
        current = enrollment_by_student.get(enrollment.student_id)
        if current is None or enrollment.status == "active":
            enrollment_by_student[enrollment.student_id] = enrollment
    result_by_student = {
        result.student_id: result
        for result in db.scalars(select(LearningResult).where(
            LearningResult.class_id == class_id,
        )).unique().all()
    }
    rows = [{
        "enrollment_id": enrollment.id,
        "enrollment_status": enrollment.status,
            "is_dropped_out": enrollment.is_dropped_out, "dropped_out_at": enrollment.dropped_out_at, "dropped_out_by": enrollment.dropped_out_by,
        "student_id": enrollment.student_id,
        "student_name": enrollment.student_name,
        "student_email": enrollment.student_email,
        "passing_score": item.evaluation_passing_score,
        "outcome_status": evaluate_course_outcome(
            item.status,
            result_by_student[enrollment.student_id].final_score if enrollment.student_id in result_by_student else None,
            item.evaluation_passing_score,
        ),
        "result": result_by_student.get(enrollment.student_id),
    } for enrollment in enrollment_by_student.values()]
    teaching = class_teaching_completion(db, item)
    return {
        "items": rows, "total": len(rows), "class_status": item.status,
        "can_edit_results": user.role == "teacher" and item.status in ("pending", "ongoing"),
        "can_enter_final_score": user.role == "teacher" and item.status == "ongoing" and teaching["teaching_complete"],
        "final_score_entry_issues": teaching["issues"],
    }


@router.patch("/classes/{class_id}/learning-results/{student_id}", response_model=ManagedLearningResultResponse)
def patch_learning_result(
    class_id: UUID,
    student_id: UUID,
    data: LearningResultPatch,
    user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    with database_write(db, CONFLICT):
        apply_schedule_lock_timeout(db)
        item = find_class(db, class_id, lock=True)
        ensure_class_manager(db, item.id, user, lock=True)
        result = save_result(db, item, student_id, data, user)
    db.refresh(result)
    return result


@router.patch("/classes/{class_id}/learning-results", response_model=LearningResultBatchResponse)
def patch_learning_results_batch(
    class_id: UUID,
    data: LearningResultBatch,
    user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    with database_write(db, CONFLICT):
        apply_schedule_lock_timeout(db)
        item = find_class(db, class_id, lock=True)
        ensure_class_manager(db, item.id, user, lock=True)
        teaching = class_teaching_completion(db, item) if any("final_score" in row.model_fields_set for row in data.items) else None
        results = [save_result(db, item, row.student_id, row, user, teaching) for row in data.items]
    for result in results:
        db.refresh(result)
    return {"items": results, "total": len(results)}


@router.get("/learning-results", response_model=LearningResultListResponse)
def list_learning_results(
    student_id: UUID | None = None,
    class_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("admin", "teacher", "student")),
    db: Session = Depends(get_db),
):
    conditions = []
    if class_id is not None:
        conditions.append(LearningResult.class_id == class_id)
    if user.role == "admin":
        if student_id is not None:
            conditions.append(LearningResult.student_id == student_id)
    elif user.role == "teacher":
        conditions.append(select(TeacherAssignment.id).where(
            TeacherAssignment.class_id == LearningResult.class_id,
            TeacherAssignment.teacher_id == user.id,
            TeacherAssignment.status == "active",
        ).exists())
        if student_id is not None:
            conditions.append(LearningResult.student_id == student_id)
    else:
        if student_id is not None and student_id != user.id:
            raise HTTPException(status_code=403, detail="Khong duoc xem ket qua cua hoc vien khac")
        conditions.append(LearningResult.student_id == user.id)
    base = select(LearningResult).where(*conditions)
    results = db.scalars(base.order_by(LearningResult.updated_at.desc(), LearningResult.id).offset(offset).limit(limit)).unique().all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {"items": results, "total": total}
