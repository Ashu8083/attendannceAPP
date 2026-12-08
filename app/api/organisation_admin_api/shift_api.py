from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.schemas.shift_schema import ShiftCreate, ShiftResponse, ShiftUpdate
from app.service.shift_service import ShiftService

router = APIRouter(
    prefix="/shifts",
    tags=["Shift"],
)


@router.post("/", response_model=ShiftResponse)
async def create_shift(
    request: ShiftCreate,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.create_shift(request)


@router.get("/{shift_id}", response_model=ShiftResponse)
async def get_shift(
    shift_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    shift = await service.get_shift(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    return shift


@router.get("/", response_model=list[ShiftResponse])
async def get_all_shifts(db: AsyncSession = Depends(get_db)):
    service = ShiftService(db)
    return await service.get_all_shifts()


@router.get(
    "/organisation/{organisation_id}",
    response_model=list[ShiftResponse],
)
async def get_organisation_shifts(
    organisation_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.get_organisation_shifts(organisation_id)


@router.put("/{shift_id}", response_model=ShiftResponse)
async def update_shift(
    shift_id: int,
    request: ShiftUpdate,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    shift = await service.update_shift(shift_id, request)
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    return shift


@router.delete("/{shift_id}")
async def delete_shift(
    shift_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    if not await service.delete_shift(shift_id):
        raise HTTPException(status_code=404, detail="Shift not found")
    return {"message": "Shift deleted successfully"}
