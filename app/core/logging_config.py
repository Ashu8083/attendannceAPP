import logging
import os
from logging.handlers import RotatingFileHandler

from app.core.loggingfilter import LoggingFilter

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

formatter = logging.Formatter(
    "%(asctime)s | %(request_id)s | %(levelname)s | %(name)s | %(message)s"
)

request_filter = LoggingFilter()

app_handler = RotatingFileHandler(
    filename=f"{LOG_DIR}/app.log",
    maxBytes=10 * 1024 * 1024,  # 10 MB
    backupCount=5,
)
app_handler.addFilter(request_filter)
app_handler.setFormatter(formatter)

error_handler = RotatingFileHandler(
    filename=f"{LOG_DIR}/error.log",
    maxBytes=10 * 1024 * 1024,
    backupCount=5,
)
error_handler.setLevel(logging.ERROR)
error_handler.addFilter(request_filter)
error_handler.setFormatter(formatter)

logger = logging.getLogger("attendance")
logger.setLevel(logging.INFO)
logger.handlers.clear()
logger.addHandler(app_handler)
logger.addHandler(error_handler)
