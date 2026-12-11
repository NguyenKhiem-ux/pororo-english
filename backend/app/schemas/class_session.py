from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


SessionStatus = Literal["scheduled", "completed", "cancelled"]


class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    session_date: date


class SessionGenerate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID


class SessionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Literal["completed", "cancelled"]
    reason: str = Field(min_length=5, max_length=500)
    confirm_not_held: bool = Field(default=False, strict=True)


class SessionCancellation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=5, max_length=500)
    confirm_not_held: bool = Field(default=False, strict=True)


class SessionRoomChange(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    room_id: UUID
    expected_room_id: UUID
    reason: str = Field(min_length=5, max_length=500)


class SessionMakeup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_date: date
    shift_code: Literal["evening_1", "evening_2"]
    room_id: UUID


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    class_id: UUID
    class_name: str
    teacher_assignment_id: UUID
    teacher_id: UUID
    teacher_name: str
    room_allocation_id: UUID | None
    makeup_for_session_id: UUID | None
    room_id: UUID
    room_name: str
    session_date: date
    shift_code: Literal["evening_1", "evening_2"]
    start_time: time
    end_time: time
    status: SessionStatus
    cancellation_reason: str | None
    cancellation_exception_reason: str | None
    cancelled_by: UUID | None
    cancelled_at: datetime | None
    confirmation_exception_reason: str | None
    confirmed_by: UUID | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    class_status: str | None = None
    cancellation_allowed: bool = False
    cancellation_requires_confirmation: bool = False
    cancellation_block_reason: str | None = None
    room_change_allowed: bool = False
    room_change_block_reason: str | None = None
    replacement_session_id: UUID | None = None
    replacement_session_date: date | None = None


class SessionListResponse(BaseModel):
    items: list[SessionResponse]
    total: int


class SessionGenerateResponse(BaseModel):
    items: list[SessionResponse]
    created: int = Field(ge=0)
    skipped: int = Field(default=0, ge=0)
    skipped_dates: list[date] = Field(default_factory=list)


class RoomChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    session_id: UUID
    old_room_id: UUID
    old_room_name: str
    new_room_id: UUID
    new_room_name: str
    changed_by: UUID
    changed_by_name: str
    changed_at: datetime
    reason: str
    is_exception: bool


class RoomChangeListResponse(BaseModel):
    items: list[RoomChangeResponse]
    total: int
