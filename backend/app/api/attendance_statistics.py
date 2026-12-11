from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database import get_db
from app.schemas.attendance_statistics import ClassAttendanceList, ClassAttendanceStudents, PageSize, StudentAttendanceHistory
from app.schemas.english_class import ClassStatus
from app.services.attendance_statistics import class_student_statistics, list_class_statistics, student_attendance_history


router = APIRouter(
    prefix="/admin/attendance-statistics", tags=["Admin - Attendance Statistics"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.get("/classes", response_model=ClassAttendanceList)
def list_classes(
    q: str = Query(default="", max_length=150), teacher_id: UUID | None = None,
    status: ClassStatus | None = None, limit: PageSize = Query(default=10),
    offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    return list_class_statistics(db, q, teacher_id, status, limit, offset)


@router.get("/classes/{class_id}/students", response_model=ClassAttendanceStudents)
def class_students(
    class_id: UUID, q: str = Query(default="", max_length=150),
    limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return class_student_statistics(db, class_id, q, limit, offset)


@router.get("/classes/{class_id}/students/{student_id}/history", response_model=StudentAttendanceHistory)
def student_history(
    class_id: UUID, student_id: UUID, limit: PageSize = Query(default=10),
    offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    return student_attendance_history(db, class_id, student_id, limit, offset)
