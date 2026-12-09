from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.auth.permission_check import PermissionChecker
from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import get_employee_document_service
from app.enums.employee_document_enum import EmployeeDocumentType
from app.exceptions.custom_exception import (
    DocumentSizeExceeded,
    EmployeeNotFound,
    PermissionDenied,
)
from app.schemas.employee_document_schema import (
    EmployeeDocumentDeleteResponse,
    EmployeeDocumentResponse,
)
from app.service.employee_document_service import (
    EmployeeDocumentService,
    UploadedFilePayload,
)

MAX_UPLOAD_READ_BYTES = 10 * 1024 * 1024

employee_document_router = APIRouter(tags=["Employee Documents"])


def _require_org_id(request: Request) -> UUID:
    auth = getattr(request.state, "auth", None)
    org_id = getattr(auth, "organisation_id", None) if auth else None
    if org_id is None:
        raise PermissionDenied()
    return org_id


def _require_self_context(request: Request) -> tuple[UUID, UUID]:
    auth = getattr(request.state, "auth", None)
    org_id = getattr(auth, "organisation_id", None) if auth else None
    emp_id = getattr(auth, "employee_id", None) if auth else None
    if org_id is None:
        raise PermissionDenied()
    if emp_id is None:
        raise EmployeeNotFound()
    return emp_id, org_id


async def _read_upload(upload: UploadFile) -> UploadedFilePayload:
    content = await upload.read(MAX_UPLOAD_READ_BYTES + 1)
    if len(content) > MAX_UPLOAD_READ_BYTES:
        raise DocumentSizeExceeded("Document file exceeds 10MB limit")
    return content, (upload.filename or ""), upload.content_type


async def _collect_bulk_uploads(
    photo: UploadFile | None,
    aadhaar: UploadFile | None,
    pan: UploadFile | None,
    resume: UploadFile | None,
) -> dict[EmployeeDocumentType, UploadedFilePayload]:
    uploads = {
        EmployeeDocumentType.PHOTO: photo,
        EmployeeDocumentType.AADHAAR: aadhaar,
        EmployeeDocumentType.PAN: pan,
        EmployeeDocumentType.RESUME: resume,
    }
    collected: dict[EmployeeDocumentType, UploadedFilePayload] = {}
    for doc_type, upload in uploads.items():
        if upload is not None:
            collected[doc_type] = await _read_upload(upload)
    return collected


# ------------------------------------------------------------------
# Employee Self-Service Document Endpoints
# ------------------------------------------------------------------


@employee_document_router.post(
    "/organisation-user/documents/upload",
    response_model=EmployeeDocumentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def upload_self_documents(
    request: Request,
    photo: UploadFile | None = File(default=None),
    aadhaar: UploadFile | None = File(default=None),
    pan: UploadFile | None = File(default=None),
    resume: UploadFile | None = File(default=None),
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    employee_id, organisation_id = _require_self_context(request)
    files = await _collect_bulk_uploads(photo, aadhaar, pan, resume)
    result = await service.upload_documents(
        organisation_id=organisation_id,
        files=files,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message="Employee documents stored successfully",
    )


@employee_document_router.post(
    "/organisation-user/documents/{document_type}",
    response_model=EmployeeDocumentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def upload_self_single_document(
    request: Request,
    document_type: EmployeeDocumentType,
    file: UploadFile = File(...),
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    employee_id, organisation_id = _require_self_context(request)
    file_bytes, filename, content_type = await _read_upload(file)
    result = await service.upload_single_document(
        organisation_id=organisation_id,
        document_type=document_type,
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message=f"{document_type.value} document stored successfully",
    )


@employee_document_router.get(
    "/organisation-user/documents",
    response_model=EmployeeDocumentResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_self_documents(
    request: Request,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    employee_id, organisation_id = _require_self_context(request)
    result = await service.get_documents(
        organisation_id=organisation_id,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message="Employee documents fetched successfully",
    )


@employee_document_router.get(
    "/organisation-user/documents/{document_type}/download",
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def download_self_document(
    request: Request,
    document_type: EmployeeDocumentType,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    employee_id, organisation_id = _require_self_context(request)
    file_path, download_name = await service.get_document_file(
        organisation_id=organisation_id,
        document_type=document_type,
        employee_id=employee_id,
    )
    return FileResponse(path=str(file_path), filename=download_name)


@employee_document_router.delete(
    "/organisation-user/documents/{document_type}",
    response_model=EmployeeDocumentDeleteResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def delete_self_document(
    request: Request,
    document_type: EmployeeDocumentType,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    employee_id, organisation_id = _require_self_context(request)
    result = await service.delete_document(
        organisation_id=organisation_id,
        document_type=document_type,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message=f"{document_type.value} document deleted successfully",
    )


# ------------------------------------------------------------------
# Organisation Admin / HR Employee Document Endpoints
# ------------------------------------------------------------------


@employee_document_router.post(
    "/employees/{employee_code}/documents/upload",
    response_model=EmployeeDocumentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(PermissionChecker("employee.update", "ORGANISATION"))],
)
async def upload_employee_documents(
    request: Request,
    employee_code: str,
    photo: UploadFile | None = File(default=None),
    aadhaar: UploadFile | None = File(default=None),
    pan: UploadFile | None = File(default=None),
    resume: UploadFile | None = File(default=None),
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    organisation_id = _require_org_id(request)
    files = await _collect_bulk_uploads(photo, aadhaar, pan, resume)
    result = await service.upload_documents(
        organisation_id=organisation_id,
        files=files,
        employee_code=employee_code,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message="Employee documents stored successfully",
    )


@employee_document_router.post(
    "/employees/{employee_code}/documents/{document_type}",
    response_model=EmployeeDocumentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(PermissionChecker("employee.update", "ORGANISATION"))],
)
async def upload_employee_single_document(
    request: Request,
    employee_code: str,
    document_type: EmployeeDocumentType,
    file: UploadFile = File(...),
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    organisation_id = _require_org_id(request)
    file_bytes, filename, content_type = await _read_upload(file)
    result = await service.upload_single_document(
        organisation_id=organisation_id,
        document_type=document_type,
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
        employee_code=employee_code,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message=f"{document_type.value} document stored successfully",
    )


@employee_document_router.get(
    "/employees/{employee_code}/documents",
    response_model=EmployeeDocumentResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_employee_documents(
    request: Request,
    employee_code: str,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    organisation_id = _require_org_id(request)
    result = await service.get_documents(
        organisation_id=organisation_id,
        employee_code=employee_code,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message="Employee documents fetched successfully",
    )


@employee_document_router.get(
    "/employees/{employee_code}/documents/{document_type}/download",
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def download_employee_document(
    request: Request,
    employee_code: str,
    document_type: EmployeeDocumentType,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    organisation_id = _require_org_id(request)
    file_path, download_name = await service.get_document_file(
        organisation_id=organisation_id,
        document_type=document_type,
        employee_code=employee_code,
    )
    return FileResponse(path=str(file_path), filename=download_name)


@employee_document_router.delete(
    "/employees/{employee_code}/documents/{document_type}",
    response_model=EmployeeDocumentDeleteResponse,
    dependencies=[Depends(PermissionChecker("employee.delete", "ORGANISATION"))],
)
async def delete_employee_document(
    request: Request,
    employee_code: str,
    document_type: EmployeeDocumentType,
    service: EmployeeDocumentService = Depends(get_employee_document_service),
):
    organisation_id = _require_org_id(request)
    result = await service.delete_document(
        organisation_id=organisation_id,
        document_type=document_type,
        employee_code=employee_code,
    )
    return CommonJSONResponse(
        content=result,
        status_code=status.HTTP_200_OK,
        message=f"{document_type.value} document deleted successfully",
    )
