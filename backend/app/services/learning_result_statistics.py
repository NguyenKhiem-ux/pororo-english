import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import CTE

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.learning_result import LearningResult, course_outcome_expression
from app.models.user import User
from app.services.attendance_statistics import class_metadata, search_pattern
from app.services.session_lifecycle import teaching_completion, teaching_progress_query


@dataclass(frozen=True)
class ResultStatisticsScope:
    students: CTE
    classes: CTE


def result_statistics_scope(class_ids: list[UUID], as_of: datetime) -> ResultStatisticsScope:
    partition = (Enrollment.class_id, Enrollment.student_id)
    invalid = or_(
        Enrollment.enrolled_at.is_(None), User.role.is_(None), User.role != "student",
        Enrollment.status.is_(None), Enrollment.status.not_in(("active", "cancelled")),
        and_(Enrollment.status == "active", Enrollment.cancelled_at.is_not(None)),
        and_(Enrollment.status == "cancelled", Enrollment.cancelled_at.is_(None)),
        and_(Enrollment.cancelled_at.is_not(None), Enrollment.enrolled_at.is_not(None),
             Enrollment.cancelled_at < Enrollment.enrolled_at),
    )
    eligible = case((EnglishClass.status == "completed", and_(
        Enrollment.enrolled_at <= EnglishClass.completed_at,
        or_(Enrollment.cancelled_at.is_(None), Enrollment.cancelled_at > EnglishClass.completed_at),
    )), else_=Enrollment.status == "active")
    passing_score = case((EnglishClass.status == "completed", EnglishClass.passing_score_snapshot), else_=Course.passing_score)
    ranked = select(
        Enrollment.class_id, Enrollment.student_id, Enrollment.id.label("enrollment_id"),
        Enrollment.status.label("enrollment_status"), Enrollment.enrolled_at, Enrollment.cancelled_at,
        Enrollment.dropped_out_at, Enrollment.dropped_out_by, Enrollment.dropped_out_at.is_not(None).label("is_dropped_out"),
        User.full_name.label("student_name"), User.email.label("student_email"),
        EnglishClass.status.label("class_status"), EnglishClass.completed_at,
        passing_score.label("passing_score"),
        func.count().over(partition_by=partition).label("enrollment_count"),
        func.bool_or(Enrollment.status == "active").over(partition_by=partition).label("currently_enrolled"),
        func.bool_or(eligible).over(partition_by=partition).label("evaluation_eligible"),
        func.bool_or(invalid).over(partition_by=partition).label("invalid_history"),
        func.row_number().over(partition_by=partition, order_by=(
            case((Enrollment.status == "active", 0), else_=1), Enrollment.enrolled_at.desc().nulls_last(), Enrollment.id.desc(),
        )).label("position"),
    ).join(User, User.id == Enrollment.student_id).join(
        EnglishClass, EnglishClass.id == Enrollment.class_id,
    ).join(Course, Course.id == EnglishClass.course_id).where(Enrollment.class_id.in_(class_ids)).cte("result_enrollments")
    roster = select(*(column for column in ranked.c if column.key != "position")).where(ranked.c.position == 1).cte("result_roster")
    known_scope = and_(
        roster.c.invalid_history.is_(False), roster.c.evaluation_eligible.is_not(None),
        or_(roster.c.class_status != "completed", roster.c.completed_at.is_not(None)),
    )
    # btrim with Python's Unicode whitespace set also handles legacy blank comments.
    whitespace = " \t\n\r\v\f\x1c\x1d\x1e\x1f\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
    has_comment = func.length(func.btrim(func.coalesce(LearningResult.comment, ""), whitespace)) > 0
    students = select(
        *roster.c, LearningResult.id.label("result_id"), LearningResult.midterm_score,
        LearningResult.final_score, LearningResult.missing_final_reason, LearningResult.comment, LearningResult.updated_at.label("result_updated_at"),
        LearningResult.midterm_score.is_not(None).label("has_midterm_score"),
        LearningResult.final_score.is_not(None).label("has_final_score"), has_comment.label("has_comment"),
        known_scope.label("evaluation_scope_known"),
        case((known_scope, roster.c.evaluation_eligible), else_=None).label("included_in_evaluation"),
        course_outcome_expression(roster.c.class_status, LearningResult.final_score, roster.c.passing_score).label("outcome_status"),
    ).select_from(roster).outerjoin(LearningResult, and_(
        LearningResult.class_id == roster.c.class_id, LearningResult.student_id == roster.c.student_id,
    )).cte("result_students")
    included = students.c.included_in_evaluation.is_(True)
    aggregates = select(
        students.c.class_id, func.count().label("historical_students"),
        func.count().filter(students.c.currently_enrolled).label("current_enrollments"),
        func.bool_and(students.c.evaluation_scope_known.is_(True)).label("evaluation_scope_known"),
        func.count().filter(included).label("evaluation_students"),
        *(func.count().filter(and_(included, students.c[f"has_{name}"])).label(f"with_{name}")
          for name in ("midterm_score", "final_score", "comment")),
        *(func.count().filter(and_(included, students.c.outcome_status == status)).label(status)
          for status in ("passed", "failed", "not_evaluated")),
    ).group_by(students.c.class_id).cte("result_counts")
    teaching = teaching_progress_query(class_ids, as_of).cte("result_teaching_counts")
    classes = select(
        EnglishClass.id.label("class_id"), EnglishClass.status.label("class_status"),
        EnglishClass.completed_at, EnglishClass.total_sessions_snapshot, passing_score.label("passing_score"),
        and_(
            or_(EnglishClass.status != "completed", EnglishClass.completed_at.is_not(None)),
            # An absent roster is empty; an existing roster must explicitly have known scope.
            case((aggregates.c.class_id.is_(None), True), else_=aggregates.c.evaluation_scope_known.is_(True)),
        ).label("evaluation_scope_known"),
        *(func.coalesce(aggregates.c[name], 0).label(name) for name in (
            "historical_students", "current_enrollments", "evaluation_students", "with_midterm_score", "with_final_score", "with_comment", "passed", "failed", "not_evaluated",
        )),
        *(func.coalesce(teaching.c[name], 0).label(name) for name in (
            "confirmed_sessions", "scheduled_sessions", "unconfirmed_sessions", "invalid_confirmed_sessions", "attendance_conflict_sessions",
        )),
    ).select_from(EnglishClass).join(Course, Course.id == EnglishClass.course_id).outerjoin(
        aggregates, aggregates.c.class_id == EnglishClass.id,
    ).outerjoin(teaching, teaching.c.class_id == EnglishClass.id).where(EnglishClass.id.in_(class_ids)).cte("class_result_statistics")
    return ResultStatisticsScope(students, classes)


def evaluation_progress(completed: int, total: int | None, due: bool | None) -> dict:
    if total is None:
        status = "unknown"
    elif total == 0:
        status = "no_students"
    elif due is None:
        status = "unknown"
    elif not due:
        status = "not_due"
    else:
        status = "complete" if completed == total else "not_started" if completed == 0 else "in_progress"
    rate = completed * 100 / total if total and due else None
    return {"completed": completed if total is not None else None, "total": total, "completion_rate": rate, "status": status}


def class_result_data(metadata, row) -> dict:
    scope_known = bool(row["evaluation_scope_known"])
    total = int(row["evaluation_students"]) if scope_known else None
    target = row["total_sessions_snapshot"]
    teaching = teaching_completion(target, row)
    completed = row["class_status"] == "completed"
    midterm_due = True if completed else None if target is None else row["class_status"] == "ongoing" and row["confirmed_sessions"] >= (target + 1) // 2
    final_due = completed or (row["class_status"] == "ongoing" and teaching["teaching_complete"])
    if target is None and not completed:
        final_due = None
    passed = int(row["passed"]) if completed and scope_known else None
    failed = int(row["failed"]) if completed and scope_known else None
    evaluated = passed + failed if passed is not None and failed is not None else None
    return {
        **metadata, "passing_score": row["passing_score"],
        "passing_score_source": "completion_snapshot" if completed else "current_course",
        "passing_score_known": row["passing_score"] is not None,
        "current_enrollments": int(row["current_enrollments"]), "historical_students": int(row["historical_students"]),
        "evaluation_students": total, "evaluation_scope_known": scope_known,
        "evaluation_scope_at": row["completed_at"] if completed else None,
        "teaching": teaching,
        "can_enter_final_score": row["class_status"] == "ongoing" and teaching["teaching_complete"],
        "midterm_progress": evaluation_progress(int(row["with_midterm_score"]), total, midterm_due),
        "final_progress": evaluation_progress(int(row["with_final_score"]), total, final_due),
        "comment_progress": evaluation_progress(int(row["with_comment"]), total, row["class_status"] in ("ongoing", "completed")),
        "officially_evaluated": evaluated, "passed": passed, "failed": failed,
        "not_evaluated": int(row["not_evaluated"]) if completed and scope_known else None,
        "pass_rate": passed * 100 / evaluated if evaluated else None,
        "missing_final_scores": total - int(row["with_final_score"]) if total is not None else None,
    }


def student_result_data(row) -> dict:
    data = {name: row[name] for name in (
        "student_id", "student_name", "student_email", "enrollment_id", "enrollment_status", "enrolled_at", "cancelled_at", "enrollment_count", "is_dropped_out", "dropped_out_at", "dropped_out_by",
        "result_id", "midterm_score", "final_score", "passing_score", "comment", "result_updated_at", "outcome_status",
        "included_in_evaluation", "has_midterm_score", "has_final_score", "has_comment",
    )}
    data["enrollment_status"] = row["enrollment_status"] if row["enrollment_status"] in ("active", "cancelled") else None
    return data


def list_result_statistics(db: Session, q: str, teacher_id: UUID | None, status: str | None, limit: int, offset: int):
    as_of = datetime.now(timezone.utc)
    metadata = class_metadata(as_of)
    conditions = []
    if q.strip():
        conditions.append(metadata.c.class_name.ilike(search_pattern(q), escape="\\"))
    if teacher_id is not None:
        conditions.append(metadata.c.teacher_id == teacher_id)
    if status is not None:
        conditions.append(metadata.c.class_status == status)
    total = db.scalar(select(func.count()).select_from(metadata).where(*conditions)) or 0
    rows = db.execute(select(metadata).where(*conditions).order_by(metadata.c.class_name, metadata.c.class_id).limit(limit).offset(offset)).mappings().all()
    if not rows:
        return {"as_of": as_of, "items": [], "total": total}
    scope = result_statistics_scope([row["class_id"] for row in rows], as_of)
    counts = {row["class_id"]: row for row in db.execute(select(scope.classes)).mappings()}
    return {"as_of": as_of, "items": [class_result_data(row, counts[row["class_id"]]) for row in rows], "total": total}


def load_result_class(db: Session, class_id: UUID, as_of: datetime):
    metadata = class_metadata(as_of)
    item = db.execute(select(metadata).where(metadata.c.class_id == class_id)).mappings().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học")
    scope = result_statistics_scope([class_id], as_of)
    counts = db.execute(select(scope.classes)).mappings().one()
    return class_result_data(item, counts), scope


def class_result_statistics(db: Session, class_id: UUID, q: str, outcome_status: str | None, limit: int, offset: int):
    as_of = datetime.now(timezone.utc)
    summary, scope = load_result_class(db, class_id, as_of)
    conditions = []
    if q.strip():
        pattern = search_pattern(q)
        conditions.append(or_(scope.students.c.student_name.ilike(pattern, escape="\\"), scope.students.c.student_email.ilike(pattern, escape="\\")))
    if outcome_status is not None:
        conditions.append(scope.students.c.outcome_status == outcome_status)
    total = db.scalar(select(func.count()).select_from(scope.students).where(*conditions)) or 0
    rows = db.execute(select(scope.students).where(*conditions).order_by(
        scope.students.c.student_name, scope.students.c.student_id,
    ).limit(limit).offset(offset)).mappings().all()
    return {"as_of": as_of, "class_summary": summary, "items": [student_result_data(row) for row in rows], "total": total}


def class_completion_check(db: Session, class_id: UUID):
    as_of = datetime.now(timezone.utc)
    summary, scope = load_result_class(db, class_id, as_of)
    roster = db.execute(select(*(scope.students.c[name] for name in (
        "student_id", "student_name", "student_email", "enrollment_id", "enrollment_count", "final_score", "missing_final_reason",
    ))).where(scope.students.c.included_in_evaluation.is_(True)).order_by(
        scope.students.c.student_id,
    )).mappings().all()
    missing = [{
        "student_id": str(row["student_id"]), "student_name": row["student_name"],
        "student_email": row["student_email"], "missing_final_reason": (row["missing_final_reason"] or "").strip() or None,
    } for row in roster if row["final_score"] is None]
    unexplained = sum(student["missing_final_reason"] is None for student in missing)
    needs_confirmation = bool(missing) and summary["class_status"] == "ongoing" and summary["evaluation_scope_known"]
    token = None
    if needs_confirmation and not unexplained:
        payload = {
            "class_id": str(class_id),
            "enrollments": [(str(row["student_id"]), str(row["enrollment_id"]), row["enrollment_count"]) for row in roster],
            "missing": [(student["student_id"], student["missing_final_reason"]) for student in missing],
        }
        token = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return {
        "as_of": as_of, "class_summary": summary,
        "can_complete_class": summary["class_status"] == "ongoing" and summary["teaching"]["teaching_complete"] and summary["evaluation_scope_known"] and not unexplained,
        "unexplained_missing_final_count": unexplained,
        "missing_final_students": missing, "missing_final_scores_token": token,
        "requires_missing_final_confirmation": needs_confirmation,
    }


def require_missing_final_confirmation(check: dict, token: str | None) -> None:
    if not check["class_summary"]["evaluation_scope_known"]:
        raise HTTPException(status_code=409, detail="Chưa xác định được phạm vi học viên cần đánh giá; cần rà soát lịch sử ghi danh")
    if check["unexplained_missing_final_count"]:
        code = "MISSING_FINAL_REASONS_REQUIRED"
        message = "Giáo viên cần bổ sung lý do cho từng học viên thiếu điểm cuối kỳ trước khi kết thúc lớp."
    elif token != check["missing_final_scores_token"]:
        code = "MISSING_FINAL_SCORES_CONFIRMATION_REQUIRED"
        message = "Hãy kiểm tra danh sách và lý do thiếu điểm hiện tại, rồi xác nhận lại."
    else:
        return
    raise HTTPException(status_code=409, detail={
        "code": code, "message": message,
        "missing_final_scores": check["class_summary"]["missing_final_scores"],
        "unexplained_missing_final_count": check["unexplained_missing_final_count"],
        "missing_final_students": check["missing_final_students"],
        "missing_final_scores_token": check["missing_final_scores_token"],
    })
