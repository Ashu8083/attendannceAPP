from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from app.enums.attandance_status import TypeAttendance


class FileService(ABC):
    @abstractmethod
    def save_attendance_image(
        self,
        organisation_id,
        employee_code,
        attendance_id,
        check_out_type: TypeAttendance,
        captured_at: datetime,
        image_bytes: bytes,
        extension: str = "jpg",
    ) -> str:
        pass

    @abstractmethod
    def save_profile_picture(
        self,
        organisation_id,
        employee_code,
        captured_at: datetime,
        image_bytes: bytes,
        extension: str = "jpg",
    ) -> str:
        pass

    @abstractmethod
    def save_employee_document(
        self,
        organisation_id,
        employee_code,
        document_type,
        captured_at: datetime,
        document_bytes: bytes,
        extension: str = "pdf",
    ) -> str:
        pass

    @abstractmethod
    def resolve_file_path(self, relative_path: str) -> Path:
        pass

    @abstractmethod
    def delete_file(self, relative_path: str) -> bool:
        pass