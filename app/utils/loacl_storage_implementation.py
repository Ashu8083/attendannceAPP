import re
import uuid
from datetime import datetime
from pathlib import Path

from app.utils.file_storage_service import FileService

_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_segment(value, fallback: str = "unknown") -> str:
    raw = value.value if hasattr(value, "value") else str(value)
    cleaned = _SAFE_SEGMENT_RE.sub("_", raw).strip("._")
    if not cleaned or cleaned in (".", ".."):
        return fallback
    return cleaned


class LocalFileService(FileService):
    def __init__(self, base_path: str = "uploads"):
        self.base_path = Path(base_path).resolve()

    def _safe_write(self, relative_parts: tuple[str, ...], filename: str, data: bytes) -> str:
        directory = (self.base_path.joinpath(*relative_parts)).resolve()
        if not directory.is_relative_to(self.base_path):
            raise ValueError("Invalid storage directory path")
        directory.mkdir(parents=True, exist_ok=True)

        file_path = (directory / filename).resolve()
        if not file_path.is_relative_to(self.base_path):
            raise ValueError("Invalid storage file path")
        file_path.write_bytes(data)
        return file_path.relative_to(self.base_path).as_posix()

    def save_attendance_image(
        self,
        organisation_id,
        employee_code,
        attendance_id,
        check_out_type,
        captured_at: datetime,
        image_bytes: bytes,
        extension: str = "jpg",
    ) -> str:
        org_seg = _safe_segment(organisation_id)
        emp_seg = _safe_segment(employee_code)
        att_seg = _safe_segment(attendance_id)
        type_seg = _safe_segment(check_out_type)
        ext_seg = _safe_segment(extension, fallback="jpg").lstrip(".")

        filename = f"{emp_seg}_{att_seg}_{type_seg}.{ext_seg}"
        return self._safe_write(
            (
                "organisations",
                org_seg,
                "attendance",
                str(captured_at.year),
                f"{captured_at.month:02d}",
                f"{captured_at.day:02d}",
            ),
            filename,
            image_bytes,
        )

    def save_profile_picture(
        self,
        organisation_id,
        employee_code,
        captured_at: datetime,
        image_bytes: bytes,
        extension: str = "jpg",
    ) -> str:
        org_seg = _safe_segment(organisation_id)
        emp_seg = _safe_segment(employee_code)
        ext_seg = _safe_segment(extension, fallback="jpg").lstrip(".")
        filename = f"profile.{ext_seg}"
        return self._safe_write(
            ("organisations", org_seg, "branches", "employees", emp_seg, "profile"),
            filename,
            image_bytes,
        )

    def save_employee_document(
        self,
        organisation_id,
        employee_code,
        document_type,
        captured_at: datetime,
        document_bytes: bytes,
        extension: str = "pdf",
    ) -> str:
        org_seg = _safe_segment(organisation_id)
        emp_seg = _safe_segment(employee_code)
        doc_seg = _safe_segment(document_type)
        ext_seg = _safe_segment(extension, fallback="pdf").lstrip(".")
        filename = (
            f"{doc_seg}_{captured_at.strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext_seg}"
        )
        return self._safe_write(
            ("organisations", org_seg, "employees", emp_seg, "documents"),
            filename,
            document_bytes,
        )

    def resolve_file_path(self, relative_path: str) -> Path:
        if not relative_path or not isinstance(relative_path, str):
            raise ValueError("Invalid storage file path")

        cleaned = relative_path.strip().lstrip("/")
        if cleaned.startswith("uploads/"):
            cleaned = cleaned[len("uploads/"):]
        if not cleaned:
            raise ValueError("Invalid storage file path")

        resolved = (self.base_path / cleaned).resolve()
        if not resolved.is_relative_to(self.base_path):
            raise ValueError("Invalid storage file path")
        return resolved

    def delete_file(self, relative_path: str) -> bool:
        try:
            file_path = self.resolve_file_path(relative_path)
        except ValueError:
            return False

        if file_path.exists() and file_path.is_file():
            file_path.unlink()
            return True
        return False
