from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.attendance import session_start_utc
from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.database import get_db
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.learning_result import LearningResult, evaluate_course_outcome
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.learning_progress import ClassProgressResponse, MyClassList, MyClassSummary, StudentProgressResponse
from app.services.attendance_statistics import class_metadata, student_class_attendance


router = APIRouter(prefix="/learning-progress", tags=["Learning Progress"])


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def preferred_enrollment(enrollments: list[Enrollment]) -> Enrollment:
    active = next((item for item in enrollments if item.status == "active"), None)
    return active or max(enrollments, key=lambda item: item.enrolled_at)


def was_enrolled(enrollments: list[Enrollment], started_at: datetime) -> bool:
    for enrollment in enrollments:
        enrolled_at = as_utc(enrollment.enrolled_at)
        cancelled_at = as_utc(enrollment.cancelled_at) if enrollment.cancelled_at else None
        if enrolled_at <= started_at and (cancelled_at is None or started_at < cancelled_at):
            return True
    return False


def result_data(result: LearningResult | None):
    if result is None:
        return None
    return {
        "midterm_score": result.midterm_score,
        "final_score": result.final_score,
        "average_score": result.average_score,
        "comment": result.comment,
        "updated_at": result.updated_at,
    }


def outcome_data(item, result: LearningResult | None):
    passing_score = item.evaluation_passing_score
    return {
        "passing_score": passing_score,
        "outcome_status": evaluate_course_outcome(
            item.status,
            result.final_score if result else None,
            passing_score,
        ),
    }


def attendance_data(
    enrollments: list[Enrollment],
    sessions: list[ClassSession],
    attendance_by_session: dict[UUID, Attendance],
):
    eligible_sessions = [
        session for session in sessions
        if was_enrolled(enrollments, session_start_utc(session))
    ]
    counts = {"present": 0, "absent": 0, "excused": 0}
    for session in eligible_sessions:
        attendance = attendance_by_session.get(session.id)
        if attendance is not None:
            counts[attendance.status] += 1
    marked = sum(counts.values())
    total = len(eligible_sessions)
    return {
        "total_sessions": total,
        "marked_sessions": marked,
        "unmarked_sessions": total - marked,
        **counts,
        "attendance_rate": round(counts["present"] * 100 / marked, 2) if marked else 0.0,
        "attendance_rate_denominator": marked,
    }


def occurred_sessions(db: Session, class_ids: list[UUID]) -> list[ClassSession]:
    if not class_ids:
        return []
    now = datetime.now(timezone.utc)
    sessions = db.scalars(select(ClassSession).where(
        ClassSession.class_id.in_(class_ids),
        ClassSession.status != "cancelled",
    )).unique().all()
    return [session for session in sessions if session_start_utc(session) <= now]


def load_progress_data(db: Session, enrollments: list[Enrollment]):
    class_ids = list({enrollment.class_id for enrollment in enrollments})
    student_ids = list({enrollment.student_id for enrollment in enrollments})
    results = db.scalars(select(LearningResult).where(
        LearningResult.class_id.in_(class_ids),
        LearningResult.student_id.in_(student_ids),
    )).unique().all() if class_ids and student_ids else []
    sessions = occurred_sessions(db, class_ids)
    session_ids = [session.id for session in sessions]
    attendance = db.scalars(select(Attendance).where(
        Attendance.session_id.in_(session_ids),
        Attendance.student_id.in_(student_ids),
    )).unique().all() if session_ids and student_ids else []
    return results, sessions, attendance


def student_progress(
    db: Session,
    student: User,
    allowed_class_ids: set[UUID] | None,
    limit: int,
    offset: int,
):
    conditions = [Enrollment.student_id == student.id]
    if allowed_class_ids is not None:
        conditions.append(Enrollment.class_id.in_(allowed_class_ids))
    enrollments = db.scalars(select(Enrollment).where(*conditions).order_by(
        Enrollment.enrolled_at.desc(), Enrollment.id,
    )).unique().all()
    by_class = defaultdict(list)
    for enrollment in enrollments:
        by_class[enrollment.class_id].append(enrollment)
    results, sessions, attendance = load_progress_data(db, enrollments)
    result_map = {(result.class_id, result.student_id): result for result in results}
    sessions_by_class = defaultdict(list)
    for session in sessions:
        sessions_by_class[session.class_id].append(session)
    attendance_map = {(item.student_id, item.session_id): item for item in attendance}
    rows = []
    for class_enrollments in by_class.values():
        enrollment = preferred_enrollment(class_enrollments)
        item = enrollment.english_class
        result = result_map.get((item.id, student.id))
        rows.append({
            "class_id": item.id,
            "class_name": item.name,
            "course_id": item.course_id,
            "course_name": item.course_name,
            "class_status": item.status,
            **outcome_data(item, result),
            "enrollment_status": enrollment.status,
            "is_dropped_out": enrollment.is_dropped_out, "dropped_out_at": enrollment.dropped_out_at, "dropped_out_by": enrollment.dropped_out_by,
            "enrolled_at": enrollment.enrolled_at,
            "cancelled_at": enrollment.cancelled_at,
            "result": result_data(result),
            "attendance": attendance_data(
                class_enrollments,
                sessions_by_class[item.id],
                {session.id: attendance_map[(student.id, session.id)] for session in sessions_by_class[item.id] if (student.id, session.id) in attendance_map},
            ),
        })
    rows.sort(key=lambda row: (row["enrolled_at"], row["class_id"]), reverse=True)
    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "student_email": student.email,
        "items": rows[offset:offset + limit],
        "total": len(rows),
    }


@router.get("/me", response_model=StudentProgressResponse)
def my_progress(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    student: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return student_progress(db, student, None, limit, offset)


def _my_class_summaries(db: Session, student_id: UUID, class_ids: list[UUID]):
    if not class_ids:
        return []
    as_of = datetime.now(timezone.utc)
    attendance = student_class_attendance(db, class_ids, student_id, as_of)
    metadata = class_metadata(as_of)
    rows = db.execute(select(
        metadata, EnglishClass.study_pattern, EnglishClass.shift_code,
        EnglishClass.start_date, EnglishClass.end_date, EnglishClass.total_sessions_snapshot,
    ).select_from(metadata).join(EnglishClass, EnglishClass.id == metadata.c.class_id).where(
        metadata.c.class_id.in_(class_ids),
    )).mappings()
    items = {}
    for row in rows:
        class_id = row["class_id"]
        if class_id not in attendance:
            continue
        target = row["total_sessions_snapshot"]
        confirmed = attendance[class_id]["confirmed_sessions"]
        pending = row["class_status"] in ("pending", "cancelled")
        items[class_id] = {
            **row, **attendance[class_id], "required_sessions": target,
            "start_date": None if pending else row["start_date"],
            "end_date": None if pending else row["end_date"],
            "remaining_to_complete": max(target - confirmed, 0) if target is not None else None,
        }
    return [items[class_id] for class_id in class_ids if class_id in items]


@router.get("/me/classes", response_model=MyClassList)
def my_classes(
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    student: User = Depends(require_roles("student")), db: Session = Depends(get_db),
):
    enrolled = select(Enrollment.class_id, func.max(Enrollment.enrolled_at).label("latest_enrollment")).where(
        Enrollment.student_id == student.id,
    ).group_by(Enrollment.class_id).subquery()
    total = db.scalar(select(func.count()).select_from(enrolled)) or 0
    ids = db.scalars(select(enrolled.c.class_id).order_by(
        enrolled.c.latest_enrollment.desc().nulls_last(), enrolled.c.class_id,
    ).offset(offset).limit(limit)).all()
    return {"items": _my_class_summaries(db, student.id, list(ids)), "total": total}


@router.get("/me/classes/{class_id}", response_model=MyClassSummary)
def my_class_detail(
    class_id: UUID, student: User = Depends(require_roles("student")), db: Session = Depends(get_db),
):
    if not db.scalar(select(Enrollment.id).where(
        Enrollment.class_id == class_id, Enrollment.student_id == student.id,
    ).limit(1)):
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp trong lịch sử ghi danh của bạn")
    items = _my_class_summaries(db, student.id, [class_id])
    if not items:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp trong lịch sử ghi danh của bạn")
    return items[0]


@router.get("/students/{student_id}", response_model=StudentProgressResponse)
def get_student_progress(
    student_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    student = db.get(User, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Khong tim thay hoc vien")
    if student.role != "student":
        raise HTTPException(status_code=409, detail="Tai khoan khong phai hoc vien")
    allowed = None
    if user.role == "teacher":
        allowed = set(db.scalars(select(TeacherAssignment.class_id).where(
            TeacherAssignment.teacher_id == user.id,
            TeacherAssignment.status == "active",
        )).all())
        if not db.scalar(select(Enrollment.id).where(
            Enrollment.student_id == student.id,
            Enrollment.class_id.in_(allowed),
        ).limit(1)):
            raise HTTPException(status_code=403, detail="Hoc vien khong thuoc lop giao vien dang phu trach")
    return student_progress(db, student, allowed, limit, offset)


@router.get("/classes/{class_id}", response_model=ClassProgressResponse)
def get_class_progress(
    class_id: UUID,
    q: str = Query(default="", max_length=150),
    enrollment_status: Literal["active", "cancelled"] | None = None,
    result_status: Literal["complete", "incomplete", "none"] | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    item = find_class(db, class_id)
    if user.role == "teacher" and not db.scalar(select(TeacherAssignment.id).where(
        TeacherAssignment.class_id == item.id,
        TeacherAssignment.teacher_id == user.id,
        TeacherAssignment.status == "active",
    ).limit(1)):
        raise HTTPException(status_code=403, detail="Giao vien khong co phan cong dang hieu luc cho lop nay")
    enrollments = db.scalars(select(Enrollment).where(
        Enrollment.class_id == item.id,
    ).order_by(Enrollment.enrolled_at.desc(), Enrollment.id)).unique().all()
    by_student = defaultdict(list)
    for enrollment in enrollments:
        by_student[enrollment.student_id].append(enrollment)
    results, sessions, attendance = load_progress_data(db, enrollments)
    result_map = {result.student_id: result for result in results}
    attendance_by_student = defaultdict(dict)
    for record in attendance:
        attendance_by_student[record.student_id][record.session_id] = record

    rows = []
    for student_enrollments in by_student.values():
        enrollment = preferred_enrollment(student_enrollments)
        student = enrollment.student
        result = result_map.get(student.id)
        state = "none" if result is None else (
            "complete" if result.final_score is not None else "incomplete"
        )
        if q.strip() and q.strip().casefold() not in f"{student.full_name} {student.email}".casefold():
            continue
        if enrollment_status is not None and enrollment.status != enrollment_status:
            continue
        if result_status is not None and state != result_status:
            continue
        rows.append({
            "student_id": student.id,
            "student_name": student.full_name,
            "student_email": student.email,
            **outcome_data(item, result),
            "enrollment_status": enrollment.status,
            "is_dropped_out": enrollment.is_dropped_out, "dropped_out_at": enrollment.dropped_out_at, "dropped_out_by": enrollment.dropped_out_by,
            "enrolled_at": enrollment.enrolled_at,
            "cancelled_at": enrollment.cancelled_at,
            "result": result_data(result),
            "attendance": attendance_data(student_enrollments, sessions, attendance_by_student[student.id]),
        })
    rows.sort(key=lambda row: (row["student_name"].casefold(), row["student_id"]))

    all_attendance = [
        attendance_data(student_enrollments, sessions, attendance_by_student[student_id])
        for student_id, student_enrollments in by_student.items()
    ]
    attendance_totals = {
        key: sum(summary[key] for summary in all_attendance)
        for key in ("total_sessions", "marked_sessions", "unmarked_sessions", "present", "absent", "excused")
    }
    marked = attendance_totals["marked_sessions"]
    attendance_totals.update(
        attendance_rate=round(attendance_totals["present"] * 100 / marked, 2) if marked else 0.0,
        attendance_rate_denominator=marked,
    )
    statistics = {
        "student_count": len(by_student),
        "active_enrollment_count": sum(
            1 for student_enrollments in by_student.values()
            if preferred_enrollment(student_enrollments).status == "active"
        ),
        "results_with_average": None,
        "class_average_score": None,
        "attendance": attendance_totals,
    }
    return {
        "class_id": item.id,
        "class_name": item.name,
        "course_id": item.course_id,
        "course_name": item.course_name,
        "class_status": item.status,
        "statistics": statistics,
        "items": rows[offset:offset + limit],
        "total": len(rows),
    }
