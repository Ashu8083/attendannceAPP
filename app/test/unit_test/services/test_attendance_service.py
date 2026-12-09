import asyncio
from datetime import date, time
from unittest.mock import patch, MagicMock
import pytest

from app.enums.attandance_status import AttendanceStatus
from app.exceptions.custom_exception import (
    EmployeeNotFound,
    FaceNotFound,
    NotPunchIn,
    TodayAttendanceAlreadyTaken,
    FaceDoseNotMatch
)
from app.models.attendance_record_model import Attendance


class TestAttendanceService:

    @patch('app.service.attendance_service.arcface_match')
    @patch('app.service.attendance_service.extract_face_embedding_db')
    @patch('app.service.attendance_service.get_distance')
    def test_punch_in_success(
            self,
            mock_distance,
            mock_extract,
            mock_match,
            attendance_service,
            employee_repo,
            attendance_repo,
            employee,
            attendance,
            employee_id,
            organisation_id,
    ):
        mock_distance.return_value = 10
        mock_extract.return_value = [0.1]
        mock_match.return_value = (0.85, 0.9)
        employee_repo.get_employee_by_employee_id.return_value = employee
        attendance_repo.get_today_punch_in.return_value = None
        attendance_repo.get_employee_today_attendance.return_value = None
        attendance_repo.create.return_value = attendance
        attendance_service.file_service.save_attendance_image.return_value = "uploads/test.jpg"

        result_attendance, storage_path = asyncio.run(
            attendance_service.punch_in_attendance(
                face_image=b"fake_image_data",
                employee_latitude=12.9716,
                employee_longitude=77.5946,
                employee_id=employee_id,
                organisation_id=organisation_id,
            )
        )

        assert result_attendance == attendance
        assert storage_path == "uploads/test.jpg"

    def test_employee_not_found(
            self,
            attendance_service,
            employee_repo,
            employee_id,
            organisation_id,
    ):
        employee_repo.get_employee_by_employee_id.return_value = None
        with pytest.raises(EmployeeNotFound):
            asyncio.run(
                attendance_service.punch_in_attendance(
                    face_image=b"fake_image_data",
                    employee_latitude=12.9716,
                    employee_longitude=77.5946,
                    employee_id=employee_id,
                    organisation_id=organisation_id,
                )
            )

    @patch("app.service.attendance_service.get_distance", return_value=10)
    def test_already_punched(
            self,
            mock_distance,
            attendance_service,
            employee_repo,
            attendance_repo,
            employee,
            employee_id,
            organisation_id,
    ):
        employee_repo.get_employee_by_employee_id.return_value = employee
        attendance_repo.get_employee_today_attendance.return_value = Attendance(
            organisation_id=organisation_id,
            employee_id=employee_id,
            attendance_date=date.today(),
            is_punchin=True,
            status=AttendanceStatus.PRESENT,
        )

        with pytest.raises(TodayAttendanceAlreadyTaken):
            asyncio.run(
                attendance_service.punch_in_attendance(
                    face_image=b"fake_image_data",
                    employee_latitude=12.9716,
                    employee_longitude=77.5946,
                    employee_id=employee_id,
                    organisation_id=organisation_id,
                )
            )

    @patch('app.service.attendance_service.arcface_match')
    @patch('app.service.attendance_service.extract_face_embedding_db')
    @patch('app.service.attendance_service.get_distance')
    def test_punch_out_success(
            self,
            mock_distance,
            mock_extract,
            mock_match,
            attendance_service,
            employee_repo,
            attendance_repo,
            employee,
            attendance,
            employee_id,
            organisation_id,
    ):
        mock_distance.return_value = 10
        mock_extract.return_value = [0.1]
        mock_match.return_value = (0.85, 0.9)
        employee_repo.get_employee_by_employee_id.return_value = employee
        attendance_repo.get_today_punch_out.return_value = None
        attendance_repo.get_employee_today_attendance.return_value = attendance
        attendance_repo.flush_update.return_value = attendance
        attendance_service.file_service.save_attendance_image.return_value = "uploads/test_out.jpg"

        result_attendance, storage_path = asyncio.run(
            attendance_service.punch_out_attendance(
                face_image=b"fake_image_data",
                employee_latitude=12.9716,
                employee_longitude=77.5946,
                employee_id=employee_id,
                organisation_id=organisation_id,
            )
        )

        assert result_attendance == attendance
        assert storage_path == "uploads/test_out.jpg"

    @patch('app.service.attendance_service.extract_face_embedding_db', return_value=[0.1])
    @patch('app.service.attendance_service.get_distance', return_value=10)
    def test_punch_in_no_face_raises_face_not_found(
            self,
            _mock_distance,
            _mock_extract,
            attendance_service,
            employee_repo,
            attendance_repo,
            employee_face_repo,
            employee,
            employee_id,
            organisation_id,
    ):
        employee_repo.get_employee_by_employee_id.return_value = employee
        attendance_repo.get_today_punch_in.return_value = None
        attendance_repo.get_employee_today_attendance.return_value = None
        employee_face_repo.get_embedding_by_employee_id.return_value = None

        with pytest.raises(FaceNotFound):
            asyncio.run(
                attendance_service.punch_in_attendance(
                    face_image=b"fake_image_data",
                    employee_latitude=12.9716,
                    employee_longitude=77.5946,
                    employee_id=employee_id,
                    organisation_id=organisation_id,
                )
            )

    @patch('app.service.attendance_service.get_distance', return_value=10)
    def test_punch_out_when_marked_absent_raises_not_punch_in(
            self,
            _mock_distance,
            attendance_service,
            employee_repo,
            attendance_repo,
            employee,
            employee_id,
            organisation_id,
    ):
        employee_repo.get_employee_by_employee_id.return_value = employee
        attendance_repo.get_today_punch_out.return_value = None
        attendance_repo.get_employee_today_attendance.return_value = Attendance(
            organisation_id=organisation_id,
            employee_id=employee_id,
            attendance_date=date.today(),
            is_punchin=False,
            status=AttendanceStatus.ABSENT,
        )

        with pytest.raises(NotPunchIn):
            asyncio.run(
                attendance_service.punch_out_attendance(
                    face_image=b"fake_image_data",
                    employee_latitude=12.9716,
                    employee_longitude=77.5946,
                    employee_id=employee_id,
                    organisation_id=organisation_id,
                )
            )

    def test_marked_absent_employee_duplicate_raises_conflict(
            self,
            attendance_service,
            attendance_repo,
            employee_repo,
            employee,
            employee_id,
            organisation_id,
    ):
        employee_repo.get_employee_by_employee_code.return_value = employee
        attendance_repo.get_employee_attendance_by_date.return_value = Attendance(
            organisation_id=organisation_id,
            employee_id=employee_id,
            attendance_date=date.today(),
            is_punchin=False,
            status=AttendanceStatus.ABSENT,
        )

        with pytest.raises(TodayAttendanceAlreadyTaken):
            asyncio.run(
                attendance_service.marked_absent_employee(
                    organisation_id=organisation_id,
                    attendance_date=date.today(),
                    employee_code="EMP001",
                )
            )


