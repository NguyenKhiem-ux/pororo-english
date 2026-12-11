from collections.abc import Mapping
from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session


UNIQUE_VIOLATION = "23505"


def unique_violation_message(exc: IntegrityError, messages: Mapping[str, str] | None) -> str | None:
    """Return the approved message for a known unique constraint, never database text."""
    if not messages or getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
        return None
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    return messages.get(constraint)


@contextmanager
def database_write(db: Session, conflict_message: str, constraint_messages: Mapping[str, str] | None = None):
    try:
        yield
        db.commit()
    except IntegrityError as exc:
        detail = unique_violation_message(exc, constraint_messages) or conflict_message
        db.rollback()
        raise HTTPException(status_code=409, detail=detail) from exc
    except OperationalError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu đang bận, vui lòng thử lại") from exc
    except Exception:
        db.rollback()
        raise
