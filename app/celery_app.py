import logging
from celery import Celery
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



celery_app.conf.update(
    imports=(
        "app.tasks.scheduler",
        "app.tasks.payroll_worker",
    ),
    timezone="Asia/Kolkata",
    enable_utc=True,
    # Testing interval: 5s (restore crontab(minute="*/5") for production)
    beat_schedule={
        "payroll-check-every-5-seconds": {
            "task": "app.tasks.get_active_organisation",
            "schedule": 5.0,
        }
    },
)