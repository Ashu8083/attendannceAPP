import logging
import os
from logging.handlers import RotatingFileHandler

from app.core.loggingfilter import LoggingFilter


class LevelRangeFilter(logging.Filter):
    """Allow only log records within the inclusive [min_level, max_level] range."""

    def __init__(self, min_level: int = logging.NOTSET, max_level: int | None = None):
        super().__init__()
        self.min_level = min_level
        self.max_level = max_level

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno < self.min_level:
            return False
        if self.max_level is not None and record.levelno > self.max_level:
            return False
        return True


def _ensure_log_dir(log_dir: str) -> None:
    """Create the target log directory, migrating any colliding legacy file."""
    if os.path.isfile(log_dir):
        legacy_path = f"{log_dir}.legacy"
        counter = 1
        while os.path.exists(legacy_path):
            legacy_path = f"{log_dir}.legacy.{counter}"
            counter += 1
        os.replace(log_dir, legacy_path)
    os.makedirs(log_dir, exist_ok=True)


def _build_rotating_handler(
    file_path: str,
    formatter: logging.Formatter,
    request_filter: logging.Filter,
    min_level: int = logging.INFO,
    max_level: int | None = None,
) -> RotatingFileHandler:
    handler = RotatingFileHandler(
        filename=file_path,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
    )
    handler.setLevel(min_level)
    handler.setFormatter(formatter)
    handler.addFilter(request_filter)
    handler.addFilter(LevelRangeFilter(min_level=min_level, max_level=max_level))
    return handler


def setup_logging(
    log_dir: str,
    logger_name: str,
    file_name: str,
    *,
    warning_file_name: str | None = None,
    error_file_name: str | None = "error.log",
    info_max_level: int | None = None,
    include_console: bool = True,
) -> logging.Logger:
    """Configure rotated file logging with strict separation between info and error logs."""
    _ensure_log_dir(log_dir)

    target_logger = logging.getLogger(logger_name)
    target_logger.setLevel(logging.INFO)

    # Ignore placeholder NullHandlers (e.g. attached by Celery) when guarding duplicates
    if any(not isinstance(handler, logging.NullHandler) for handler in target_logger.handlers):
        return target_logger
    target_logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s | %(request_id)s | "
        "%(levelname)s | %(name)s | %(message)s"
    )
    request_filter = LoggingFilter()

    resolved_info_max = (
        info_max_level
        if info_max_level is not None
        else (logging.INFO if warning_file_name else logging.WARNING)
    )
    info_handler = _build_rotating_handler(
        file_path=os.path.join(log_dir, file_name),
        formatter=formatter,
        request_filter=request_filter,
        min_level=logging.DEBUG,
        max_level=resolved_info_max,
    )
    target_logger.addHandler(info_handler)

    if warning_file_name:
        warning_handler = _build_rotating_handler(
            file_path=os.path.join(log_dir, warning_file_name),
            formatter=formatter,
            request_filter=request_filter,
            min_level=logging.WARNING,
            max_level=logging.WARNING,
        )
        target_logger.addHandler(warning_handler)

    if error_file_name:
        error_handler = _build_rotating_handler(
            file_path=os.path.join(log_dir, error_file_name),
            formatter=formatter,
            request_filter=request_filter,
            min_level=logging.ERROR,
            max_level=None,
        )
        target_logger.addHandler(error_handler)

    if include_console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.addFilter(request_filter)
        target_logger.addHandler(console_handler)

    return target_logger


def _attach_file_handlers_to_uvicorn(source_logger: logging.Logger) -> None:
    """Forward uvicorn server info/warning/error logs into separated FastAPI files."""
    uvicorn_error = logging.getLogger("uvicorn.error")
    existing_paths = {
        getattr(handler, "baseFilename", None)
        for handler in uvicorn_error.handlers
    }
    for handler in source_logger.handlers:
        if isinstance(handler, RotatingFileHandler) and handler.baseFilename not in existing_paths:
            uvicorn_error.addHandler(handler)


def setup_fastapi_logging(
    log_dir: str = "logs/fastapi",
    *,
    logger_name_prefix: str = "fastapi",
    attach_uvicorn: bool = False,
) -> dict[str, logging.Logger]:
    """Configure completely separated FastAPI log categories: info, warning, error, access."""
    app_logger = setup_logging(
        log_dir=log_dir,
        logger_name=logger_name_prefix,
        file_name="info.log",
        warning_file_name="warning.log",
        error_file_name="error.log",
        info_max_level=logging.INFO,
    )

    access_logger_name = f"{logger_name_prefix}.access"
    request_access_logger = setup_logging(
        log_dir=log_dir,
        logger_name=access_logger_name,
        file_name="access.log",
        warning_file_name=None,
        error_file_name=None,
        info_max_level=logging.INFO,
    )
    # Keep HTTP access logs isolated from info.log while allowing console visibility.
    request_access_logger.propagate = False

    if attach_uvicorn:
        _attach_file_handlers_to_uvicorn(app_logger)

    return {
        "app": app_logger,
        "access": request_access_logger,
    }


_fastapi_loggers = setup_fastapi_logging(log_dir="logs/fastapi")
logger = _fastapi_loggers["app"]
access_logger = _fastapi_loggers["access"]