from datetime import date
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


Shift = Literal["evening_1", "evening_2"]


class WeekSession(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: UUID
    session_date: date
    shift_code: Shift
    room_id: UUID


class WeekPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    week_start: date
    items: list[WeekSession] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_week(self) -> Self:
        if self.week_start.weekday() != 0:
            raise ValueError("Tuần phải bắt đầu từ thứ Hai")
        for position, item in enumerate(self.items, 1):
            if not 0 <= (item.session_date - self.week_start).days <= 6:
                raise ValueError(f"Buổi {position}: ngày học phải thuộc tuần đã chọn")
        return self
