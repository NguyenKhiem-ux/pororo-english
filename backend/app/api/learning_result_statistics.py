from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database import get_db
from app.schemas.attendance_statistics import PageSize
from app.schemas.english_class import ClassStatus
from app.schemas.learning_result import OutcomeStatus
from app.schemas.learning_result_statistics import ClassResultStudents, ResultClassList
from app.services.learning_result_statistics import class_result_statistics, list_result_statistics


router = APIRouter(
    prefix="/admin/learning-result-statistics", tags=["Admin - Learning Result Statistics"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.get("/classes", response_model=ResultClassList)
def list_classes(
    q: str = Query(default="", max_length=150), teacher_id: UUID | None = None,
    status: ClassStatus | None = None, limit: PageSize = Query(default=10),
    offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    return list_result_statistics(db, q, teacher_id, status, limit, offset)


@router.get("/classes/{class_id}/students", response_model=ClassResultStudents)
def class_students(
    class_id: UUID, q: str = Query(default="", max_length=150), outcome_status: OutcomeStatus | None = None,
    limit: PageSize = Query(default=10), offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    return class_result_statistics(db, class_id, q, outcome_status, limit, offset)
