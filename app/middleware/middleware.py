import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging_config import access_logger
from app.core.request_context import request_id_ctx


class RequestMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):

        if request.url.path == "/metrics":
            return await call_next(request)

        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        token_request_id = request_id_ctx.set(request_id)
        start = time.perf_counter()
        access_logger.info(
            f"{request.method} {request.url.path} started"
        )
        try:
            response = await call_next(request)
            duration = time.perf_counter() - start
            access_logger.info(
                f"{request.method} {request.url.path} "
                f"status={response.status_code} "
                f"duration={duration:.3f}s"
            )
            return response
        except Exception:
            duration = time.perf_counter() - start
            access_logger.info(
                f"{request.method} {request.url.path} "
                f"status=500 "
                f"duration={duration:.3f}s"
            )
            raise

        finally:
            request_id_ctx.reset(token_request_id)