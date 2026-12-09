from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.enums.employee_document_enum import EmployeeDocumentType


class EmployeeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    employee_code: str | None = None
    full_name: str | None = None
    photo_url: str | None = None
    aadhaar_document_url: str | None = None
    pan_document_url: str | None = None
    resume_url: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class EmployeeDocumentDeleteResponse(BaseModel):
    document_type: EmployeeDocumentType
    deleted: bool
    documents: EmployeeDocumentResponse
