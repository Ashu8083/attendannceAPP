from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging_config import logger
from app.core.request_context import request_id_ctx
from app.exceptions.exception import AppException
from app.exceptions.sql_exception import DatabaseInternalError


async def app_exception_handler(request: Request, exc: AppException):
    if exc.status_code >= 500:
        if not isinstance(exc, DatabaseInternalError):
            logger.error(
                "AppException %s (%s) on %s %s: %s",
                exc.status_code,
                exc.error_code,
                request.method,
                request.url.path,
                exc.message,
            )
    else:
        logger.warning(
            "AppException %s (%s) on %s %s: %s",
            exc.status_code,
            exc.error_code,
            request.method,
            request.url.path,
            exc.message,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.error_code,
                "message": exc.message,
            },
        },
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    logger.warning(
        "Validation error on %s %s (errors=%d)",
        request.method,
        request.url.path,
        len(exc.errors()),
    )
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "details": exc.errors(),
            },
        },
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    log_fn = logger.error if exc.status_code >= 500 else logger.warning
    log_fn(
        "HTTP %s on %s %s: %s",
        exc.status_code,
        request.method,
        request.url.path,
        exc.detail,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": "HTTP_ERROR",
                "message": exc.detail,
            },
        },
    )


async def generic_exception_handler(request: Request, exc: Exception):
    req_id = getattr(getattr(request, "state", None), "request_id", None)
    token = (
        request_id_ctx.set(req_id)
        if req_id and request_id_ctx.get() == "-"
        else None
    )
    try:
        logger.exception(
            "Unhandled internal error on %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
    finally:
        if token is not None:
            request_id_ctx.reset(token)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Something went wrong.",
            },
        },
    )
