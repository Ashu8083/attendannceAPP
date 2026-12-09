from datetime import time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ShiftCreate(BaseModel):
    name: str = Field(..., max_length=22)
    organisation_id: UUID | None = None
    branch_id: UUID
    start_time: time
    end_time: time
    grace_minutes: int = Field(..., ge=0)
    break_time_minutes: int = Field(default=0, ge=0)
    break_type: str = Field(default="UNPAID", min_length=1)


class ShiftUpdate(BaseModel):
    name: str | None = Field(None, max_length=22)
    branch_id: UUID | None = None
    start_time: time | None = None
    end_time: time | None = None
    grace_minutes: int | None = Field(None, ge=0)
    break_time_minutes: int | None = Field(None, ge=0)
    break_type: str | None = None


class ShiftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    organisation_id: UUID
    branch_id: UUID
    start_time: time
    end_time: time
    grace_minutes: int
    break_time_minutes: int
    break_type: str
