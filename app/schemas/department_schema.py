from uuid import UUID
from pydantic import BaseModel
from typing import List, Optional

from app.enums.departement_status import DepartmentStatusEnum


class DepartmentCreate(BaseModel):
    name : str
    branch_id: Optional[UUID] = None
   
class DepartmentResponse(BaseModel):
    name : str
    branch_id: Optional[UUID] = None
    derpartment_status : DepartmentStatusEnum

    model_config = {
        "from_attributes": True
    }

class DepartmentUpdate(BaseModel):
    departments : str
    department_status: DepartmentStatusEnum
    branch_id: Optional[UUID] = None
class DepartmentDelete(BaseModel):
    departments : str
    department_status: DepartmentStatusEnum = DepartmentStatusEnum.DELETED

class ListOfDepartment(BaseModel):
    
    departments : List[DepartmentResponse]
