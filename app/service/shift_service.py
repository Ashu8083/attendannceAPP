from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shift_model import Shift
from app.repo.shift_repo import ShiftRepository
from app.schemas.shift_schema import ShiftCreate, ShiftUpdate


class ShiftService:
    def __init__(self, db: AsyncSession):
        self.shift_repo = ShiftRepository(db)

    async def create_shift(self, request: ShiftCreate):
        shift = Shift(
            name=request.name,
            organisation_id=request.organisation_id,
            start_time=request.start_time,
            end_time=request.end_time,
            grace_minutes=request.grace_minutes,
        )
        return await self.shift_repo.create(shift)

    async def get_shift(self, shift_id: int):
        return await self.shift_repo.get_by_id(shift_id)

    async def get_all_shifts(self):
        return await self.shift_repo.get_all()

    async def get_organisation_shifts(self, organisation_id):
        return await self.shift_repo.get_by_organisation(organisation_id)

    async def update_shift(self, shift_id: int, request: ShiftUpdate):
        shift = await self.shift_repo.get_by_id(shift_id)
        if not shift:
            return None

        if request.name is not None:
            shift.name = request.name
        if request.start_time is not None:
            shift.start_time = request.start_time
        if request.end_time is not None:
            shift.end_time = request.end_time
        if request.grace_minutes is not None:
            shift.grace_minutes = request.grace_minutes

        return await self.shift_repo.update(shift)

    async def delete_shift(self, shift_id: int):
        shift = await self.shift_repo.get_by_id(shift_id)
        if not shift:
            return False
        await self.shift_repo.delete(shift)
        return True
