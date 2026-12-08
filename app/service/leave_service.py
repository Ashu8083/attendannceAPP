from datetime import datetime
from typing import List
from uuid import UUID

from app.enums.leave_status import LeaveStatus
from app.models import LeaveRequest
from app.repo.employee_repo import EmployeeRepo
from app.repo.leave_repo import LeaveRepo
from app.schemas.leave_request_schema import (
    LeaveApproval,
    LeaveCreate,
    LeaveRecordResponseList,
    LeaveResponse,
    LeaveResponseWithEmployeeCode,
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
        if branch_id is None:
            employee = await self.employee_repo.get_employee_by_id(employee_id)
            if employee is not None:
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
        return await self.leave_repo.create(leave_request)

    async def get_leave_by_id(self, leave_id: UUID) -> LeaveRequest:
        leave_record = await self.leave_repo.get_by_id(leave_id)
        if leave_record is None:
            raise ValueError(f"Leave with id {leave_id} does not exist")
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
            raise ValueError(f"Employee with code {employee_code} does not exist")

        leave_record = await self.leave_repo.get_employee_leaves(
            employee.id,
            organisation_id=organisation_id,
        )
        if not leave_record:
            raise ValueError(f"Leaves for {employee_code} do not exist")

        return LeaveRecordResponseList(
            employee_code=employee_code,
            employee_name=employee.user.full_name,
            leave_response=leave_record,
        )

    async def get_pending_leave_by_department(
        self,
        department_name: str,
        organisation_id: UUID,
    ) -> set[LeaveResponseWithEmployeeCode]:
        employees = await self.employee_repo.get_employee_by_department_name(
            department_name=department_name,
            organisation_id=organisation_id,
        )
        leave_records = set()
        for emp in employees:
            for leave_record in await self.leave_repo.get_pending_employee_leaves(
                employee_id=emp.id,
                organisation_id=organisation_id,
            ):
                leave_records.add(leave_record)
        return leave_records

    async def get_pending_leave(self, organisation_id: UUID) -> List[LeaveRequest]:
        leave_record = await self.leave_repo.get_pending_leaves(organisation_id=organisation_id)
        if not leave_record:
            raise ValueError("No leave record found")
        return leave_record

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
            raise ValueError(f"Employee with code {employee_code} does not exist")

        leave_record = await self.leave_repo.get_pending_employee_leaves(
            employee_id=employee.id,
            organisation_id=organisation_id,
        )
        return LeaveRecordResponseList(
            employee_name=employee.user.full_name,
            employee_code=employee.employee_code,
            leave_response=leave_record,
        )

    async def approve_leave(
        self,
        organisation_id: UUID,
        leave_approve_schema: LeaveApproval,
        approved_by: UUID,
        employee_code: str,
    ) -> LeaveRequest:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise ValueError(f"Employee with code {employee_code} does not exist")

        leave = await self.leave_repo.get_by_id_and_employee(
            leave_id=leave_approve_schema.leave_id,
            employee_id=employee.id,
        )
        if leave is None:
            raise ValueError(f"Leaves for {employee.employee_code} do not exist")
        if leave.status != LeaveStatus.PENDING:
            raise ValueError("Leave request already processed")

        leave.status = LeaveStatus.APPROVED
        leave.approved_by = approved_by
        leave.approved_at = datetime.now()
        return await self.leave_repo.update(leave)

    async def reject_leaves(
        self,
        organisation_id: UUID,
        leave_approve_schema: LeaveApproval,
        approved_by: UUID,
        employee_code: str,
    ) -> LeaveRequest:
        employee = await self.employee_repo.get_employee_by_employee_code(
            employee_code=employee_code,
            organisation_id=organisation_id,
        )
        if employee is None:
            raise ValueError(f"Employee with code {employee_code} does not exist")

        leave = await self.leave_repo.get_by_id_and_employee(
            leave_id=leave_approve_schema.leave_id,
            employee_id=employee.id,
        )
        if leave is None:
            raise ValueError(f"Leaves for {employee.employee_code} do not exist")
        if leave.status != LeaveStatus.PENDING:
            raise ValueError("Leave request already processed")

        leave.status = LeaveStatus.REJECTED
        leave.approved_by = approved_by
        leave.approved_at = datetime.now()
        return await self.leave_repo.update(leave)
