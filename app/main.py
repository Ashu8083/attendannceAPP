import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from prometheus_fastapi_instrumentator import Instrumentator
from fastapi import Depends, FastAPI
from fastapi.openapi.models import HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles

from app.api import all_router, auth_router
from app.core.config import settings
from app.core.logging_config import logger, setup_fastapi_logging
from app.core.response_helper import CommonJSONResponse
from app.db.database import Base, async_engine
from app.dependancy.auth_dependency import get_current_auth
from app.exceptions.exception_handaler import *
from app.face_model.face_embedding import warm_face_model
from app.middleware.middleware import RequestMiddleware
from app.redis_config.redis_config import close_redis_client
# Import models so SQLAlchemy registers them
from app.models.attendance_record_model import Attendance
from app.models.employee_models import Employee
from app.models.leave_record_model import LeaveRequest
from app.models.organisations import Organisation
from app.models.subcription_model import Subscription
from app.models.user_models import User




@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_fastapi_logging(
        log_dir="logs/fastapi",
        attach_uvicorn=True,
    )
    logger.info("FastAPI application started")
    try:
        logger.info("Verifying PostgreSQL connection...")
        async with async_engine.begin() as connection:
            await connection.execute(text("SELECT 1"))
            logger.info("PostgreSQL connection verified successfully.")

            # Development only
            await connection.run_sync(Base.metadata.create_all)
            logger.info("Database tables initialized.")

    except SQLAlchemyError:
        logger.exception("Failed to connect to PostgreSQL.")
        raise

    if settings.FACE_PREWARM_ON_STARTUP:
        try:
            await asyncio.to_thread(warm_face_model)
            logger.info("Face verification model pre-warmed successfully.")
        except Exception as exc:
            logger.warning("Skipping startup face model pre-warm: %s", exc)

    yield

    await close_redis_client()
    await async_engine.dispose()
    logger.info("Shutting down HRMS Backend...")


app = FastAPI(
    title="HRMS API",
    lifespan=lifespan,
)
bearer_scheme = HTTPBearer()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
Instrumentator().instrument(app).expose(app)
app.add_middleware(RequestMiddleware)
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

public_routers = [
    auth_router,
    "/",
]


@app.get("/")
async def home():
    return {"message": "FastAPI Server"}


Path("uploads").mkdir(parents=True, exist_ok=True)
app.mount(
    "/uploads",
    StaticFiles(directory="uploads"),
    name="uploads",
)

for router in all_router:
    if router in public_routers:
        app.include_router(router, default_response_class=CommonJSONResponse)
    else:
        app.include_router(
            router,
            default_response_class=CommonJSONResponse,
            dependencies=[Depends(get_current_auth)],
        )
