import logging
from celery import Celery
from celery.schedules import crontab
from celery.signals import (
    setup_logging,
    worker_ready,
    worker_shutdown,
    beat_init,
)
from app.core.config import settings
from app.core.logging_config import setup_logging as configure_logging

redis_client = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}"

celery_app = Celery(
    "runamarga",
    broker=f"{redis_client}/0",
    backend=f"{redis_client}/1",
)

@setup_logging.connect
def configure_celery_logging(**kwargs):
    celery_logger = configure_logging(
        log_dir="logs/celery",
        logger_name="celery",
        file_name="worker.log",
    )
    celery_logger.propagate = False


worker_logger = logging.getLogger("celery.worker")


@worker_ready.connect
def worker_started(sender=None, **kwargs):
    worker_logger.info("Celery Worker Started")


@worker_shutdown.connect
def worker_stopped(sender=None, **kwargs):
    worker_logger.info("Celery Worker Stopped")


@beat_init.connect
def configure_beat_logging(sender=None, **kwargs):
    beat_logger = configure_logging(
        log_dir="logs/celery",
        logger_name="celery.beat",
        file_name="beat.log",
    )
    beat_logger.propagate = False



_window_start = max(0, min(23, settings.PAYROLL_WINDOW_START_HOUR))
_window_end_inclusive = max(_window_start, min(23, settings.PAYROLL_WINDOW_END_HOUR - 1))

celery_app.conf.update(
    imports=(
        "app.tasks.scheduler",
        "app.tasks.payroll_worker",
    ),
    timezone=settings.PAYROLL_WINDOW_TIMEZONE,
    enable_utc=True,
    beat_schedule={
        "payroll-nightly-1am-to-6am-check": {
            "task": "app.tasks.get_active_organisation",
            "schedule": crontab(
                minute="*/5",
                hour=f"{_window_start}-{_window_end_inclusive}",
            ),
        }
    },
)