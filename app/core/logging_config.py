import logging
import os

from logging.handlers import RotatingFileHandler
from app.core.loggingfilter import LoggingFilter


def setup_logging(
    log_dir: str,
    logger_name: str,
    file_name: str
):

    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(request_id)s | "
        "%(levelname)s | %(name)s | %(message)s"
    )

    request_filter = LoggingFilter()

    # Application log
    app_handler = RotatingFileHandler(
        filename=os.path.join(log_dir, file_name),
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
    )

    app_handler.setFormatter(formatter)
    app_handler.addFilter(request_filter)

    # Error log
    error_handler = RotatingFileHandler(
        filename=os.path.join(log_dir, "error.log"),
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
    )

    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    error_handler.addFilter(request_filter)

    # Console logging
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(request_filter)

    logger.addHandler(app_handler)
    logger.addHandler(error_handler)
    logger.addHandler(console_handler)

    return logger


logger = setup_logging(
    log_dir="logs",
    logger_name="fastapi",
    file_name="fastapi",
)