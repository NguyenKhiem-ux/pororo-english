from typing import Literal

from pydantic import BaseModel

from app.schemas.account import AccountProfileResponse


class ConsultantProfileResponse(AccountProfileResponse):
    role: Literal["consultant"]


class ConsultantListResponse(BaseModel):
    items: list[ConsultantProfileResponse]
    total: int
