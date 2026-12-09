import asyncio
import logging
from pathlib import Path
from types import SimpleNamespace
import uuid
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request as StarletteRequest

from app.auth.auth_cntx import AuthContext
from app.dependancy.auth_dependency import get_current_auth
from app.dependancy.service_dependancy import get_employee_document_service
from app.enums.employee_document_enum import EmployeeDocumentType
from app.exceptions.custom_exception import (
    DocumentSizeExceeded,
    EmployeeDocumentNotFound,
    EmployeeNotFound,
    UnsupportedDocumentFormat,
)
from app.exceptions.sql_exception import DatabaseInternalError
from app.main import app
from app.models.employee_documents_model import EmployeeDocuments
from app.repo.employee_document_repo import EmployeeDocumentRepo
from app.service.employee_document_service import EmployeeDocumentService
from app.utils.loacl_storage_implementation import LocalFileService


def _make_employee(organisation_id: uuid.UUID, employee_id: uuid.UUID | None = None):
    return SimpleNamespace(
        id=employee_id or uuid.uuid4(),
        organisation_id=organisation_id,
        employee_code="EMP001",
        user=SimpleNamespace(full_name="Test Employee"),
        employee_details=SimpleNamespace(full_name="Test Employee"),
    )


def test_local_file_service_document_storage_and_traversal_guard(tmp_path: Path):
    storage = LocalFileService(base_path=str(tmp_path))
    org_id = uuid.uuid4()

    rel_path = storage.save_employee_document(
        organisation_id=org_id,
        employee_code="EMP001",
        document_type=EmployeeDocumentType.AADHAAR,
        captured_at=SimpleNamespace(strftime=lambda fmt: "20261210033000"),
        document_bytes=b"%PDF-1.4 test content",
        extension="pdf",
    )
    assert f"organisations/{org_id}/employees/EMP001/documents/aadhaar_" in rel_path
    assert rel_path.endswith(".pdf")

    resolved = storage.resolve_file_path(f"/uploads/{rel_path}")
    assert resolved.exists()
    assert resolved.read_bytes() == b"%PDF-1.4 test content"

    with pytest.raises(ValueError):
        storage.resolve_file_path("../../etc/passwd")

    assert storage.delete_file("../../etc/passwd") is False
    assert storage.delete_file(rel_path) is True
    assert not resolved.exists()


def test_employee_document_repo_logs_error_and_rolls_back(caplog):
    db = AsyncMock()
    db.execute.side_effect = SQLAlchemyError("relation employee_documents timeout")
    repo = EmployeeDocumentRepo(db)

    with caplog.at_level(logging.ERROR, logger="attendance"):
        with pytest.raises(DatabaseInternalError):
            asyncio.run(repo.get_by_employee_id(uuid.uuid4()))

    db.rollback.assert_awaited_once()
    assert any(
        "EmployeeDocumentRepo.get_by_employee_id" in rec.getMessage()
        for rec in caplog.records
    )


def test_employee_document_service_upload_get_delete_and_cleanup(tmp_path: Path):
    org_id = uuid.uuid4()
    employee = _make_employee(org_id)
    storage = LocalFileService(base_path=str(tmp_path))

    employee_repo = AsyncMock()
    employee_repo.get_employee_by_employee_id.return_value = employee
    employee_repo.get_employee_by_employee_code.return_value = employee

    stored_rows: dict[uuid.UUID, EmployeeDocuments] = {}

    async def _get_doc(emp_id):
        return stored_rows.get(emp_id)

    async def _save_doc(doc: EmployeeDocuments):
        if getattr(doc, "id", None) is None:
            doc.id = uuid.uuid4()
        stored_rows[doc.employee_id] = doc
        return doc

    doc_repo = AsyncMock()
    doc_repo.get_by_employee_id.side_effect = _get_doc
    doc_repo.save.side_effect = _save_doc

    service = EmployeeDocumentService(
        document_repo=doc_repo,
        employee_repo=employee_repo,
        file_service=storage,
    )

    # Bulk upload multiple document types
    bulk_res = asyncio.run(
        service.upload_documents(
            organisation_id=org_id,
            employee_id=employee.id,
            files={
                EmployeeDocumentType.PHOTO: (b"jpgbytes", "photo.jpg", "image/jpeg"),
                EmployeeDocumentType.AADHAAR: (b"%PDF aadhaar", "aadhaar.pdf", "application/pdf"),
                EmployeeDocumentType.PAN: (b"pngbytes", "pan.png", "image/png"),
                EmployeeDocumentType.RESUME: (b"%PDF resume", "resume.pdf", "application/pdf"),
            },
        )
    )
    assert bulk_res.employee_code == "EMP001"
    assert bulk_res.photo_url.startswith("/uploads/")
    assert bulk_res.aadhaar_document_url.startswith("/uploads/")
    assert bulk_res.pan_document_url.startswith("/uploads/")
    assert bulk_res.resume_url.startswith("/uploads/")

    old_aadhaar_file = storage.resolve_file_path(bulk_res.aadhaar_document_url)
    assert old_aadhaar_file.exists()

    # Re-uploading replaces previous Aadhaar file on disk cleanly
    updated_res = asyncio.run(
        service.upload_single_document(
            organisation_id=org_id,
            document_type=EmployeeDocumentType.AADHAAR,
            file_bytes=b"%PDF new aadhaar",
            filename="aadhaar_new.pdf",
            content_type="application/pdf",
            employee_code="EMP001",
        )
    )
    assert updated_res.aadhaar_document_url != bulk_res.aadhaar_document_url
    assert not old_aadhaar_file.exists()
    assert storage.resolve_file_path(updated_res.aadhaar_document_url).exists()

    # Fetch and download
    fetched = asyncio.run(service.get_documents(organisation_id=org_id, employee_code="EMP001"))
    assert fetched.pan_document_url == bulk_res.pan_document_url

    file_path, dl_name = asyncio.run(
        service.get_document_file(
            organisation_id=org_id,
            document_type=EmployeeDocumentType.PAN,
            employee_code="EMP001",
        )
    )
    assert file_path.exists()
    assert dl_name == "EMP001_pan.png"

    # Delete PAN only
    deleted = asyncio.run(
        service.delete_document(
            organisation_id=org_id,
            document_type=EmployeeDocumentType.PAN,
            employee_code="EMP001",
        )
    )
    assert deleted.deleted is True
    assert deleted.documents.pan_document_url is None
    assert not file_path.exists()

    with pytest.raises(EmployeeDocumentNotFound):
        asyncio.run(
            service.get_document_file(
                organisation_id=org_id,
                document_type=EmployeeDocumentType.PAN,
                employee_code="EMP001",
            )
        )


def test_employee_document_service_validation_and_orphan_rollback(tmp_path: Path):
    org_id = uuid.uuid4()
    employee = _make_employee(org_id)
    storage = LocalFileService(base_path=str(tmp_path))

    employee_repo = AsyncMock()
    employee_repo.get_employee_by_employee_id.return_value = employee

    doc_repo = AsyncMock()
    doc_repo.get_by_employee_id.return_value = None

    service = EmployeeDocumentService(
        document_repo=doc_repo,
        employee_repo=employee_repo,
        file_service=storage,
    )

    # Photo cannot be a PDF
    with pytest.raises(UnsupportedDocumentFormat):
        asyncio.run(
            service.upload_single_document(
                organisation_id=org_id,
                employee_id=employee.id,
                document_type=EmployeeDocumentType.PHOTO,
                file_bytes=b"%PDF-1.4",
                filename="photo.pdf",
                content_type="application/pdf",
            )
        )

    # Oversized photo > 5MB
    with pytest.raises(DocumentSizeExceeded):
        asyncio.run(
            service.upload_single_document(
                organisation_id=org_id,
                employee_id=employee.id,
                document_type=EmployeeDocumentType.PHOTO,
                file_bytes=b"a" * (5 * 1024 * 1024 + 1),
                filename="big.jpg",
                content_type="image/jpeg",
            )
        )

    # Orphaned files removed if DB persistence fails
    doc_repo.save.side_effect = DatabaseInternalError()
    with pytest.raises(DatabaseInternalError):
        asyncio.run(
            service.upload_single_document(
                organisation_id=org_id,
                employee_id=employee.id,
                document_type=EmployeeDocumentType.RESUME,
                file_bytes=b"%PDF resume",
                filename="cv.pdf",
                content_type="application/pdf",
            )
        )
    leftover_files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert leftover_files == []

    # Missing employee raises EmployeeNotFound
    employee_repo.get_employee_by_employee_id.return_value = None
    with pytest.raises(EmployeeNotFound):
        asyncio.run(
            service.get_documents(organisation_id=org_id, employee_id=employee.id)
        )


def test_employee_document_routes_self_and_admin(tmp_path: Path):
    org_id = uuid.uuid4()
    employee = _make_employee(org_id)
    storage = LocalFileService(base_path=str(tmp_path))

    employee_repo = AsyncMock()
    employee_repo.get_employee_by_employee_id.return_value = employee
    employee_repo.get_employee_by_employee_code.return_value = employee

    stored_rows: dict[uuid.UUID, EmployeeDocuments] = {}

    async def _get_doc(emp_id):
        return stored_rows.get(emp_id)

    async def _save_doc(doc: EmployeeDocuments):
        if getattr(doc, "id", None) is None:
            doc.id = uuid.uuid4()
        stored_rows[doc.employee_id] = doc
        return doc

    doc_repo = AsyncMock()
    doc_repo.get_by_employee_id.side_effect = _get_doc
    doc_repo.save.side_effect = _save_doc

    service = EmployeeDocumentService(
        document_repo=doc_repo,
        employee_repo=employee_repo,
        file_service=storage,
    )

    permissions_holder = {"perms": {"employee.view"}}

    def _override_auth(request: StarletteRequest):
        ctx = AuthContext(
            user_id=uuid.uuid4(),
            organisation_id=org_id,
            employee_id=employee.id,
            system_role="ORGANISATION",
            permissions=permissions_holder["perms"],
        )
        request.state.auth = ctx
        return ctx

    app.dependency_overrides[get_employee_document_service] = lambda: service
    app.dependency_overrides[get_current_auth] = _override_auth

    try:
        client = TestClient(app)

        # Self-service bulk upload (photo + aadhaar)
        resp = client.post(
            "/organisation-user/documents/upload",
            files={
                "photo": ("self.jpg", b"photo-data", "image/jpeg"),
                "aadhaar": ("aadhaar.pdf", b"%PDF-aadhaar-data", "application/pdf"),
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["photo_url"].startswith("/uploads/")
        assert body["data"]["aadhaar_document_url"].startswith("/uploads/")

        # Self-service download returns file bytes directly
        dl_resp = client.get("/organisation-user/documents/aadhaar/download")
        assert dl_resp.status_code == 200
        assert dl_resp.content == b"%PDF-aadhaar-data"

        # Regular employee without employee.update cannot upload for others
        forbidden = client.post(
            "/employees/EMP001/documents/pan",
            files={"file": ("pan.png", b"pan-data", "image/png")},
        )
        assert forbidden.status_code == 403

        # Grant HR permissions and verify admin upload + fetch + delete
        permissions_holder["perms"] = {
            "employee.view",
            "employee.update",
            "employee.delete",
        }
        admin_upload = client.post(
            "/employees/EMP001/documents/pan",
            files={"file": ("pan.png", b"pan-data", "image/png")},
        )
        assert admin_upload.status_code == 200
        assert admin_upload.json()["data"]["pan_document_url"].startswith("/uploads/")

        admin_get = client.get("/employees/EMP001/documents")
        assert admin_get.status_code == 200
        assert admin_get.json()["data"]["employee_code"] == "EMP001"

        admin_del = client.delete("/employees/EMP001/documents/pan")
        assert admin_del.status_code == 200
        assert admin_del.json()["data"]["deleted"] is True
        assert admin_del.json()["data"]["documents"]["pan_document_url"] is None
    finally:
        app.dependency_overrides.clear()
