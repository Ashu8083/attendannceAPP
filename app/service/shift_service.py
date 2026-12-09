from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions.custom_exception import BranchNotFound
from app.exceptions.exception import AppException
from app.models.shift_model import Shift
from app.repo.shift_repo import ShiftRepository
from app.schemas.shift_schema import ShiftCreate, ShiftUpdate


class ShiftService:
    def __init__(self, db: AsyncSession):
        self.shift_repo = ShiftRepository(db)

    async def create_shift(
        self,
        request: ShiftCreate,
        organisation_id: UUID | None = None,
    ):
        resolved_org_id = organisation_id or request.organisation_id
        if resolved_org_id is None:
            raise AppException(
                message="organisation_id is required",
                status_code=400,
                error_code="ORGANISATION_ID_REQUIRED",
            )

        branch_exists = await self.shift_repo.branch_belongs_to_organisation(
            branch_id=request.branch_id,
            organisation_id=resolved_org_id,
        )
        if not branch_exists:
            raise BranchNotFound(str(request.branch_id))

        shift = Shift(
            name=request.name,
            organisation_id=resolved_org_id,
            branch_id=request.branch_id,
            start_time=request.start_time,
            end_time=request.end_time,
            grace_minutes=request.grace_minutes,
            break_time_minutes=request.break_time_minutes,
            break_type=request.break_type,
        )
        return await self.shift_repo.create(shift)

    async def get_shift(
        self,
        shift_id: int,
        organisation_id: UUID | None = None,
    ):
        shift = await self.shift_repo.get_by_id(
            shift_id=shift_id,
            organisation_id=organisation_id,
        )
        if not shift:
            raise AppException(
                message="Shift not found",
                status_code=404,
                error_code="SHIFT_NOT_FOUND",
            )
        return shift

    async def get_all_shifts(self, organisation_id: UUID | None = None):
        if organisation_id is not None:
            return await self.shift_repo.get_by_organisation(organisation_id)
        return await self.shift_repo.get_all()

    async def get_organisation_shifts(self, organisation_id: UUID):
        return await self.shift_repo.get_by_organisation(organisation_id)

    async def update_shift(
        self,
        shift_id: int,
        request: ShiftUpdate,
        organisation_id: UUID | None = None,
    ):
        shift = await self.shift_repo.get_by_id(
            shift_id=shift_id,
            organisation_id=organisation_id,
        )
        if not shift:
            raise AppException(
                message="Shift not found",
                status_code=404,
                error_code="SHIFT_NOT_FOUND",
            )

        if request.branch_id is not None:
            resolved_org_id = organisation_id or shift.organisation_id
            branch_exists = await self.shift_repo.branch_belongs_to_organisation(
                branch_id=request.branch_id,
                organisation_id=resolved_org_id,
            )
            if not branch_exists:
                raise BranchNotFound(str(request.branch_id))
            shift.branch_id = request.branch_id

        if request.name is not None:
            shift.name = request.name
        if request.start_time is not None:
            shift.start_time = request.start_time
        if request.end_time is not None:
            shift.end_time = request.end_time
        if request.grace_minutes is not None:
            shift.grace_minutes = request.grace_minutes
        if request.break_time_minutes is not None:
            shift.break_time_minutes = request.break_time_minutes
        if request.break_type is not None:
            shift.break_type = request.break_type

        return await self.shift_repo.update(shift)

    async def delete_shift(
        self,
        shift_id: int,
        organisation_id: UUID | None = None,
    ):
        shift = await self.shift_repo.get_by_id(
            shift_id=shift_id,
            organisation_id=organisation_id,
        )
        if not shift:
            raise AppException(
                message="Shift not found",
                status_code=404,
                error_code="SHIFT_NOT_FOUND",
            )
        await self.shift_repo.delete(shift)
        return True
