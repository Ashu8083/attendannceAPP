from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

redis_client = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}"

celery_app = Celery(
    "runamarga",
    broker=f"{redis_client}/{settings.REDIS_DB}",
    backend=f"{redis_client}/{settings.REDIS_DB}",
)

celery_app.conf.update(
    imports=(
        "app.tasks.scheduler",
        "app.tasks.payroll_worker",
    ),
    timezone="Asia/Kolkata",
    enable_utc=True,
    beat_schedule={
        "payroll-check-every-5-minutes": {
            "task": "app.tasks.get_active_organisation",
            "schedule": crontab(minute="*/5"),
        }
    },
)