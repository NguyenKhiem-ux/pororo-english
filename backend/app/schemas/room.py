from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RoomInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    capacity: int = Field(strict=True, gt=0, le=2147483647)
    status: Literal["active", "inactive"] = "active"

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        return " ".join(value.split()) if isinstance(value, str) else value


class RoomResponse(RoomInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime
    updated_at: datetime


class RoomListResponse(BaseModel):
    items: list[RoomResponse]
    total: int


class AllocationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room_id: UUID


class AllocationCreate(AllocationUpdate):
    class_id: UUID


class AllocationResponse(AllocationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    room_name: str
    room_usable: bool
    class_name: str
    study_pattern: str
    shift_code: str
    status: Literal["active", "cancelled"]
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None


class AllocationListResponse(BaseModel):
    items: list[AllocationResponse]
    total: int
