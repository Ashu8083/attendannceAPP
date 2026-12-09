import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Mapping
from uuid import UUID

from app.core.logging_config import logger
from app.enums.employee_document_enum import EmployeeDocumentType
from app.exceptions.custom_exception import (
    DocumentSizeExceeded,
    EmployeeDocumentNotFound,
    EmployeeNotFound,
    UnsupportedDocumentFormat,
)
from app.exceptions.exception import AppException
from app.models.employee_documents_model import EmployeeDocuments
from app.repo.employee_document_repo import EmployeeDocumentRepo
from app.repo.employee_repo import EmployeeRepo
from app.schemas.employee_document_schema import (
    EmployeeDocumentDeleteResponse,
    EmployeeDocumentResponse,
)
from app.utils.file_storage_service import FileService

IMAGE_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "webp"})
IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
DOCUMENT_EXTENSIONS = frozenset({"pdf", "jpg", "jpeg", "png", "webp"})
DOCUMENT_MIME_TYPES = frozenset(
    {"application/pdf", "image/jpeg", "image/png", "image/webp"}
)


@dataclass(frozen=True)
class DocumentRule:
    field_name: str
    allowed_extensions: frozenset[str]
    allowed_mime_types: frozenset[str]
    max_bytes: int


_DOCUMENT_RULES: dict[EmployeeDocumentType, DocumentRule] = {
    EmployeeDocumentType.PHOTO: DocumentRule(
        field_name="photo_url",
        allowed_extensions=IMAGE_EXTENSIONS,
        allowed_mime_types=IMAGE_MIME_TYPES,
        max_bytes=5 * 1024 * 1024,
    ),
    EmployeeDocumentType.AADHAAR: DocumentRule(
        field_name="aadhaar_document_url",
        allowed_extensions=DOCUMENT_EXTENSIONS,
        allowed_mime_types=DOCUMENT_MIME_TYPES,
        max_bytes=10 * 1024 * 1024,
    ),
    EmployeeDocumentType.PAN: DocumentRule(
        field_name="pan_document_url",
        allowed_extensions=DOCUMENT_EXTENSIONS,
        allowed_mime_types=DOCUMENT_MIME_TYPES,
        max_bytes=10 * 1024 * 1024,
    ),
    EmployeeDocumentType.RESUME: DocumentRule(
        field_name="resume_url",
        allowed_extensions=DOCUMENT_EXTENSIONS,
        allowed_mime_types=DOCUMENT_MIME_TYPES,
        max_bytes=10 * 1024 * 1024,
    ),
}

UploadedFilePayload = tuple[bytes, str, str | None]


def _to_public_url(stored_path: str | None) -> str | None:
    if not stored_path:
        return None
    if stored_path.startswith(("/", "http://", "https://")):
        return stored_path
    if stored_path.startswith("uploads/"):
        return f"/{stored_path}"
    return f"/uploads/{stored_path}"


class EmployeeDocumentService:
    def __init__(
        self,
        document_repo: EmployeeDocumentRepo,
        employee_repo: EmployeeRepo,
        file_service: FileService,
    ):
        self.document_repo = document_repo
        self.employee_repo = employee_repo
        self.file_service = file_service

    async def _resolve_employee(
        self,
        organisation_id: UUID,
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ):
        if employee_id is not None:
            employee = await self.employee_repo.get_employee_by_employee_id(
                employee_id=employee_id,
                organisation_id=organisation_id,
            )
        elif employee_code is not None:
            employee = await self.employee_repo.get_employee_by_employee_code(
                organisation_id=organisation_id,
                employee_code=employee_code,
            )
        else:
            employee = None

        if employee is None:
            raise EmployeeNotFound()
        return employee

    @staticmethod
    def _validate_file(
        document_type: EmployeeDocumentType,
        file_bytes: bytes,
        filename: str,
        content_type: str | None,
    ) -> str:
        rule = _DOCUMENT_RULES[document_type]

        if not file_bytes:
            raise AppException(
                message=f"{document_type.value} document file cannot be empty",
                status_code=400,
                error_code="EMPTY_DOCUMENT_FILE",
            )

        if len(file_bytes) > rule.max_bytes:
            max_mb = rule.max_bytes // (1024 * 1024)
            raise DocumentSizeExceeded(
                f"{document_type.value} file exceeds {max_mb}MB limit"
            )

        extension = Path(filename or "").suffix.lower().lstrip(".")
        if extension not in rule.allowed_extensions:
            allowed = ", ".join(sorted(rule.allowed_extensions))
            raise UnsupportedDocumentFormat(
                f"Unsupported format for {document_type.value}. Allowed: {allowed}"
            )

        if (
            content_type
            and content_type != "application/octet-stream"
            and content_type not in rule.allowed_mime_types
        ):
            raise UnsupportedDocumentFormat(
                f"Unsupported content type '{content_type}' for {document_type.value}"
            )

        return extension

    @staticmethod
    def _serialize(document: EmployeeDocuments, employee) -> EmployeeDocumentResponse:
        user = getattr(employee, "user", None)
        details = getattr(employee, "employee_details", None)
        full_name = (
            getattr(user, "full_name", None)
            or getattr(details, "full_name", None)
        )
        return EmployeeDocumentResponse(
            id=document.id,
            employee_id=document.employee_id,
            employee_code=getattr(employee, "employee_code", None),
            full_name=full_name,
            photo_url=_to_public_url(document.photo_url),
            aadhaar_document_url=_to_public_url(document.aadhaar_document_url),
            pan_document_url=_to_public_url(document.pan_document_url),
            resume_url=_to_public_url(document.resume_url),
            created_at=document.created_at,
            updated_at=document.updated_at,
        )

    async def _cleanup_files(self, paths: list[str]) -> None:
        for path in paths:
            try:
                await asyncio.to_thread(self.file_service.delete_file, path)
            except Exception as exc:
                logger.warning("Failed to delete stored document '%s': %s", path, exc)

    async def upload_documents(
        self,
        organisation_id: UUID,
        files: Mapping[EmployeeDocumentType, UploadedFilePayload],
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ) -> EmployeeDocumentResponse:
        if not files:
            raise AppException(
                message="At least one document file must be provided",
                status_code=400,
                error_code="NO_DOCUMENTS_PROVIDED",
            )

        employee = await self._resolve_employee(
            organisation_id=organisation_id,
            employee_id=employee_id,
            employee_code=employee_code,
        )

        validated: list[tuple[EmployeeDocumentType, bytes, str]] = []
        for doc_type, (file_bytes, filename, content_type) in files.items():
            ext = self._validate_file(doc_type, file_bytes, filename, content_type)
            validated.append((doc_type, file_bytes, ext))

        doc_record = await self.document_repo.get_by_employee_id(employee.id)
        if doc_record is None:
            doc_record = EmployeeDocuments(employee_id=employee.id)

        captured_at = datetime.now()
        written_paths: list[str] = []
        replaced_paths: list[str] = []

        try:
            for doc_type, file_bytes, ext in validated:
                stored_path = await asyncio.to_thread(
                    self.file_service.save_employee_document,
                    organisation_id=organisation_id,
                    employee_code=employee.employee_code,
                    document_type=doc_type,
                    captured_at=captured_at,
                    document_bytes=file_bytes,
                    extension=ext,
                )
                written_paths.append(stored_path)

                field_name = _DOCUMENT_RULES[doc_type].field_name
                old_path = getattr(doc_record, field_name, None)
                if old_path and old_path != stored_path:
                    replaced_paths.append(old_path)
                setattr(doc_record, field_name, stored_path)

            saved_record = await self.document_repo.save(doc_record)
        except Exception:
            # Avoid leaving orphaned files on disk when storage or DB persistence fails.
            await self._cleanup_files(written_paths)
            raise

        await self._cleanup_files(replaced_paths)
        return self._serialize(saved_record, employee)

    async def upload_single_document(
        self,
        organisation_id: UUID,
        document_type: EmployeeDocumentType,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ) -> EmployeeDocumentResponse:
        return await self.upload_documents(
            organisation_id=organisation_id,
            files={document_type: (file_bytes, filename, content_type)},
            employee_id=employee_id,
            employee_code=employee_code,
        )

    async def get_documents(
        self,
        organisation_id: UUID,
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ) -> EmployeeDocumentResponse:
        employee = await self._resolve_employee(
            organisation_id=organisation_id,
            employee_id=employee_id,
            employee_code=employee_code,
        )
        doc_record = await self.document_repo.get_by_employee_id(employee.id)
        if doc_record is None:
            raise EmployeeDocumentNotFound()
        return self._serialize(doc_record, employee)

    async def delete_document(
        self,
        organisation_id: UUID,
        document_type: EmployeeDocumentType,
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ) -> EmployeeDocumentDeleteResponse:
        employee = await self._resolve_employee(
            organisation_id=organisation_id,
            employee_id=employee_id,
            employee_code=employee_code,
        )
        doc_record = await self.document_repo.get_by_employee_id(employee.id)
        if doc_record is None:
            raise EmployeeDocumentNotFound()

        field_name = _DOCUMENT_RULES[document_type].field_name
        existing_path = getattr(doc_record, field_name, None)
        if not existing_path:
            raise EmployeeDocumentNotFound(
                f"{document_type.value} document not found for employee"
            )

        setattr(doc_record, field_name, None)
        saved_record = await self.document_repo.save(doc_record)
        await self._cleanup_files([existing_path])

        return EmployeeDocumentDeleteResponse(
            document_type=document_type,
            deleted=True,
            documents=self._serialize(saved_record, employee),
        )

    async def get_document_file(
        self,
        organisation_id: UUID,
        document_type: EmployeeDocumentType,
        employee_id: UUID | None = None,
        employee_code: str | None = None,
    ) -> tuple[Path, str]:
        employee = await self._resolve_employee(
            organisation_id=organisation_id,
            employee_id=employee_id,
            employee_code=employee_code,
        )
        doc_record = await self.document_repo.get_by_employee_id(employee.id)
        if doc_record is None:
            raise EmployeeDocumentNotFound()

        field_name = _DOCUMENT_RULES[document_type].field_name
        stored_path = getattr(doc_record, field_name, None)
        if not stored_path:
            raise EmployeeDocumentNotFound(
                f"{document_type.value} document not found for employee"
            )

        try:
            file_path = await asyncio.to_thread(
                self.file_service.resolve_file_path, stored_path
            )
        except ValueError as exc:
            raise EmployeeDocumentNotFound("Document path is invalid") from exc

        if not file_path.exists() or not file_path.is_file():
            raise EmployeeDocumentNotFound("Document file is missing from storage")

        download_name = f"{employee.employee_code}_{document_type.value}{file_path.suffix}"
        return file_path, download_name
