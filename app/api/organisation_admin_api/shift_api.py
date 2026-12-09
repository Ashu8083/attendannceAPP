from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.permission_check import PermissionChecker
from app.db.database import get_db
from app.exceptions.custom_exception import PermissionDenied
from app.schemas.shift_schema import ShiftCreate, ShiftResponse, ShiftUpdate
from app.service.shift_service import ShiftService

router = APIRouter(
    prefix="/shifts",
    tags=["Shift"],
)


def _require_org_scope(request: Request) -> UUID | None:
    auth = request.state.auth
    if auth.system_role == "SYSTEM":
        return None
    if auth.organisation_id is None:
        raise PermissionDenied()
    return auth.organisation_id


@router.post(
    "/",
    response_model=ShiftResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def create_shift(
    http_request: Request,
    request: ShiftCreate,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.create_shift(
        request,
        organisation_id=http_request.state.auth.organisation_id,
    )


@router.get(
    "/{shift_id}",
    response_model=ShiftResponse,
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_shift(
    http_request: Request,
    shift_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.get_shift(
        shift_id,
        organisation_id=_require_org_scope(http_request),
    )


@router.get(
    "/",
    response_model=list[ShiftResponse],
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_all_shifts(
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.get_all_shifts(
        organisation_id=_require_org_scope(http_request)
    )


@router.get(
    "/organisation/{organisation_id}",
    response_model=list[ShiftResponse],
    dependencies=[Depends(PermissionChecker("employee.view", "ORGANISATION"))],
)
async def get_organisation_shifts(
    http_request: Request,
    organisation_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    scoped_org_id = _require_org_scope(http_request)
    if scoped_org_id is not None and scoped_org_id != organisation_id:
        raise PermissionDenied()
    service = ShiftService(db)
    return await service.get_organisation_shifts(organisation_id)


@router.put(
    "/{shift_id}",
    response_model=ShiftResponse,
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def update_shift(
    http_request: Request,
    shift_id: int,
    request: ShiftUpdate,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    return await service.update_shift(
        shift_id,
        request,
        organisation_id=_require_org_scope(http_request),
    )


@router.delete(
    "/{shift_id}",
    dependencies=[Depends(PermissionChecker("shift.manage", "ORGANISATION"))],
)
async def delete_shift(
    http_request: Request,
    shift_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = ShiftService(db)
    await service.delete_shift(
        shift_id,
        organisation_id=_require_org_scope(http_request),
    )
    return {"message": "Shift deleted successfully"}
