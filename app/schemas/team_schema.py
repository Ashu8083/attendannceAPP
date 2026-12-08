import uuid
from pydantic import  BaseModel

class CreateTeam(BaseModel):
    name: str
    department_id: int
    branch_id: uuid.UUID | None = None
    team_head : uuid.UUID
    description: str | None = None
    is_activated: bool

class UpdateTeam(BaseModel):
    name: str | None = None
    branch_id: uuid.UUID | None = None
    team_head: uuid.UUID | None = None
    description: str | None = None
    is_activated: bool | None = None

class TeamSearchFilter(BaseModel):
    department_id: int | None = None
    branch_id: uuid.UUID | None = None
    name: str | None = None
    is_activated: bool | None = None



