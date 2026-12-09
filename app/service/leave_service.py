from datetime import datetime
from typing import List
from uuid import UUID

from app.enums.leave_status import LeaveStatus
from app.exceptions.custom_exception import EmployeeNotFound
from app.exceptions.exception import AppException
from app.models import LeaveRequest
from app.repo.employee_repo import EmployeeRepo
from app.repo.leave_repo import LeaveRepo
from app.schemas.leave_request_schema import (
    LeaveApproval,
    LeaveCreate,
    LeaveRecordResponseList,
    LeaveResponse,
    LeaveResponseWithEmployeeCode,
    LeaveUpdate,
)


class LeaveService:
    def __init__(self, leave_repo: LeaveRepo, employee_repo: EmployeeRepo):
        self.leave_repo = leave_repo
        self.employee_repo = employee_repo

    async def apply_leave(
        self,
        leave_schema: LeaveCreate,
        employee_id: UUID,
        organisation_id: UUID | None = None,
        branch_id: UUID | None = None,
    ) -> LeaveResponse:
        if leave_schema.start_date > leave_schema.end_date:
            raise AppException(
                message="start_date cannot be after end_date",
                status_code=400,
                error_code="INVALID_LEAVE_DATE_RANGE",
            )

        if branch_id is None or organisation_id is None:
            employee = await self.employee_repo.get_employee_by_id(employee_id)
            if employee is None:
                raise EmployeeNotFound()
            if branch_id is None:
                branch_id = employee.organisation_branch_id
            if organisation_id is None:
                organisation_id = employee.organisation_id

        leave_request = LeaveRequest(
            employee_id=employee_id,
            organization_id=organisation_id,
            branch_id=branch_id,
            start_date=leave_schema.start_date,
            end_date=leave_schema.end_date,
            status=LeaveStatus.PENDING,
            reason=leave_schema.reason,
        )
        created = await self.leave_repo.create(leave_request)
        return LeaveResponse.model_validate(created)

    async def get_leave_by_id(
        self,
        leave_id: UUID,
        organisation_id: UUID | None = None,
    ) -> LeaveRequest:
        leave_record = await self.leave_repo.get_by_id(leave_id)
        if leave_record is None or (
            organisation_id is not None and leave_record.organization_id != organisation_id
        ):
            raise AppException(
                message=f"Leave with id {leave_id} does not exist",
                status_code=404,
                error_code="LEAVE_NOT_FOUND",
            )
        return leave_record

    async def get_employee_leave(
        self,
        employee_code: str,
        organisation_id: UUID,
    ) -> LeaveRecordResponseList:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise EmployeeNotFound()

        leave_record = await self.leave_repo.get_employee_leaves(
            employee.id,
            organisation_id=organisation_id,
        )
        return LeaveRecordResponseList(
            employee_code=employee_code,
            employee_name=employee.user.full_name if employee.user else "",
            leave_response=[LeaveResponse.model_validate(item) for item in leave_record],
        )

    async def get_employee_leave_by_id(
        self,
        employee_id: UUID,
        organisation_id: UUID,
    ) -> LeaveRecordResponseList:
        employee = await self.employee_repo.get_employee_by_employee_id(
            employee_id=employee_id,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise EmployeeNotFound()

        leave_record = await self.leave_repo.get_employee_leaves(
            employee.id,
            organisation_id=organisation_id,
        )
        return LeaveRecordResponseList(
            employee_code=employee.employee_code,
            employee_name=employee.user.full_name if employee.user else "",
            leave_response=[LeaveResponse.model_validate(item) for item in leave_record],
        )

    async def get_pending_leave_by_department(
        self,
        department_name: str,
        organisation_id: UUID,
    ) -> List[LeaveResponseWithEmployeeCode]:
        employees = await self.employee_repo.get_employee_by_department_name(
            department_name=department_name,
            organisation_id=organisation_id,
        )
        leave_records: List[LeaveResponseWithEmployeeCode] = []
        for emp in employees:
            pending_list = await self.leave_repo.get_pending_employee_leaves(
                employee_id=emp.id,
                organisation_id=organisation_id,
            )
            for leave_record in pending_list:
                leave_records.append(
                    LeaveResponseWithEmployeeCode(
                        id=leave_record.id,
                        employee_code=emp.employee_code,
                        start_date=leave_record.start_date,
                        end_date=leave_record.end_date,
                        reason=leave_record.reason,
                        status=leave_record.status,
                        approved_by=leave_record.approved_by,
                        approved_at=leave_record.approved_at,
                    )
                )
        return leave_records

    async def get_pending_leave(self, organisation_id: UUID) -> List[LeaveRequest]:
        return await self.leave_repo.get_pending_leaves(organisation_id=organisation_id)

    async def get_approved_leaves(
        self,
        organisation_id: UUID,
        department_name: str | None = None,
    ) -> List[LeaveResponseWithEmployeeCode]:
        records = await self.leave_repo.get_by_organisation_and_status(
            organisation_id=organisation_id,
            status=LeaveStatus.APPROVED,
            department_name=department_name,
        )
        return [
            LeaveResponseWithEmployeeCode(
                id=record.id,
                employee_code=record.employee.employee_code if record.employee else "",
                start_date=record.start_date,
                end_date=record.end_date,
                reason=record.reason,
                status=record.status,
                approved_by=record.approved_by,
                approved_at=record.approved_at,
            )
            for record in records
        ]

    async def get_rejected_leaves(
        self,
        organisation_id: UUID,
        employee_code: str | None = None,
    ) -> List[LeaveResponseWithEmployeeCode]:
        records = await self.leave_repo.get_by_organisation_and_status(
            organisation_id=organisation_id,
            status=LeaveStatus.REJECTED,
            employee_code=employee_code,
        )
        return [
            LeaveResponseWithEmployeeCode(
                id=record.id,
                employee_code=record.employee.employee_code if record.employee else "",
                start_date=record.start_date,
                end_date=record.end_date,
                reason=record.reason,
                status=record.status,
                approved_by=record.approved_by,
                approved_at=record.approved_at,
            )
            for record in records
        ]

    async def update_employee_leave(
        self,
        organisation_id: UUID,
        employee_code: str,
        leave_id: UUID,
        update_data: LeaveUpdate,
    ) -> LeaveResponse:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise EmployeeNotFound()

        leave = await self.leave_repo.get_by_id_and_employee(
            leave_id=leave_id,
            employee_id=employee.id,
        )
        if leave is None or leave.organization_id != organisation_id:
            raise AppException(
                message=f"Leave request for {employee.employee_code} does not exist",
                status_code=404,
                error_code="LEAVE_NOT_FOUND",
            )
        if leave.status != LeaveStatus.PENDING:
            raise AppException(
                message="Only pending leave requests can be updated",
                status_code=409,
                error_code="LEAVE_ALREADY_PROCESSED",
            )

        new_start = update_data.start_date or leave.start_date
        new_end = update_data.end_date or leave.end_date
        if new_start > new_end:
            raise AppException(
                message="start_date cannot be after end_date",
                status_code=400,
                error_code="INVALID_LEAVE_DATE_RANGE",
            )

        updated = await self.leave_repo.update(leave, update_data)
        return LeaveResponse.model_validate(updated)

    async def get_employee_pending_leave(
        self,
        employee_code: str,
        organisation_id: UUID,
    ) -> LeaveRecordResponseList:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise EmployeeNotFound()

        leave_record = await self.leave_repo.get_pending_employee_leaves(
            employee_id=employee.id,
            organisation_id=organisation_id,
        )
        return LeaveRecordResponseList(
            employee_name=employee.user.full_name if employee.user else "",
            employee_code=employee.employee_code,
            leave_response=[LeaveResponse.model_validate(item) for item in leave_record],
        )

    async def _update_leave_status(
        self,
        organisation_id: UUID,
        leave_approve_schema: LeaveApproval,
        approved_by: UUID,
        employee_code: str,
        target_status: LeaveStatus,
    ) -> LeaveRequest:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise EmployeeNotFound()

        leave = await self.leave_repo.get_by_id_and_employee(
            leave_id=leave_approve_schema.leave_id,
            employee_id=employee.id,
        )
        if leave is None or leave.organization_id != organisation_id:
            raise AppException(
                message=f"Leave request for {employee.employee_code} does not exist",
                status_code=404,
                error_code="LEAVE_NOT_FOUND",
            )
        if leave.status != LeaveStatus.PENDING:
            raise AppException(
                message="Leave request already processed",
                status_code=409,
                error_code="LEAVE_ALREADY_PROCESSED",
            )

        leave.status = target_status
        leave.approved_by = approved_by
        leave.approved_at = datetime.now()
        return await self.leave_repo.update(leave)

    async def approve_leave(
        self,
        organisation_id: UUID,
        leave_approve_schema: LeaveApproval,
        approved_by: UUID,
        employee_code: str,
    ) -> LeaveRequest:
        return await self._update_leave_status(
            organisation_id=organisation_id,
            leave_approve_schema=leave_approve_schema,
            approved_by=approved_by,
            employee_code=employee_code,
            target_status=LeaveStatus.APPROVED,
        )

    async def reject_leaves(
        self,
        organisation_id: UUID,
        leave_approve_schema: LeaveApproval,
        approved_by: UUID,
        employee_code: str,
    ) -> LeaveRequest:
        return await self._update_leave_status(
            organisation_id=organisation_id,
            leave_approve_schema=leave_approve_schema,
            approved_by=approved_by,
            employee_code=employee_code,
            target_status=LeaveStatus.REJECTED,
        )
