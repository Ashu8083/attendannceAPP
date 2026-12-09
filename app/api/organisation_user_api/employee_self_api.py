from fastapi import APIRouter, Depends, File, HTTPException, Request, Security, UploadFile, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer

from app.core.response_helper import CommonJSONResponse
from app.dependancy.service_dependancy import (
    get_employee_face_service,
    get_employee_service,
)
from app.exceptions.custom_exception import EmployeeNotFound
from app.schemas.employee_schema import EmployeeResponse
from app.service.employee_face_service import EmployeeFaceService
from app.service.employee_services import EmployeeService

employee_self_router = APIRouter(
    prefix="/organisation-user",
    tags=["organisation-user"],
)
bearer_scheme = HTTPBearer()

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _require_employee_context(request: Request):
    auth = getattr(request.state, "auth", None)
    employee_id = getattr(auth, "employee_id", None) if auth else None
    if employee_id is None:
        raise EmployeeNotFound()
    return employee_id, auth.organisation_id


async def _read_image_upload(upload: UploadFile) -> bytes:
    if upload.content_type and upload.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPG, PNG and WEBP images are allowed",
        )
    image_bytes = await upload.read(MAX_IMAGE_BYTES + 1)
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file is empty",
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file exceeds 5MB limit",
        )
    return image_bytes


@employee_self_router.get("/employee", response_model=EmployeeResponse)
async def get_self_by_employee_api(
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee_id, organisation_id = _require_employee_context(request)
    employee = await employee_service.get_employee_by_empID_service(
        organisation_id=organisation_id,
        employee_id=employee_id,
    )
    return CommonJSONResponse(
        status_code=200,
        content=EmployeeResponse.model_validate(employee),
        message="Employee fetched successfully",
    )


@employee_self_router.get("/employee-profile-image")
async def get_employee_face_url(
    request: Request,
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee_id, _ = _require_employee_context(request)
    profile_image = await employee_service.get_employee_profile_picture(
        employee_id=employee_id
    )
    image_url = (
        profile_image
        if not profile_image or profile_image.startswith(("/", "http://", "https://"))
        else f"/uploads/{profile_image}"
    )
    return CommonJSONResponse(
        status_code=200,
        content={"profile_image_url": image_url},
        message="Profile image fetched successfully",
    )


@employee_self_router.post("/employee-face-register")
async def register_employee_face(
    request: Request,
    credentials=Security(bearer_scheme),
    image_file: UploadFile = File(...),
    employee_face_service: EmployeeFaceService = Depends(get_employee_face_service),
):
    _require_employee_context(request)
    image_bytes = await _read_image_upload(image_file)
    await employee_face_service.register_employee_face(image_bytes, request)
    return JSONResponse(
        status_code=201,
        content={
            "success": True,
            "message": "Face successfully registered",
        },
    )


@employee_self_router.post("/employee-face-verify")
async def verify_employee_face(
    request: Request,
    image_file: UploadFile = File(...),
    employee_face_service: EmployeeFaceService = Depends(get_employee_face_service),
):
    _require_employee_context(request)
    image_bytes = await _read_image_upload(image_file)
    data = await employee_face_service.verify_employee_face(request, image_bytes)
    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "data": data,
        },
    )


@employee_self_router.post("/employee-profile-image")
async def upload_employee_profile_picture(
    request: Request,
    image: UploadFile = File(...),
    employee_service: EmployeeService = Depends(get_employee_service),
):
    employee_id, organisation_id = _require_employee_context(request)
    image_bytes = await _read_image_upload(image)
    return await employee_service.create_update_employee_profile_image(
        employee_id=employee_id,
        organisation=organisation_id,
        image_byte=image_bytes,
        filename=image.filename or "profile.jpg",
        content_type=image.content_type or "image/jpeg",
    )
