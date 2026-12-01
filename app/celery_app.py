from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

redis_client = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}"

celery_app = Celery(
    "runamarga",
    broker=f"{redis_client}/0",
    backend=f"{redis_client}/1",
)

celery_app.conf.update(
    imports=(
        "app.tasks.scheduler",
    ),

    timezone="Asia/Kolkata",
    enable_utc=True,

    beat_schedule={
        "payroll-check-every-5-minutes": {
            "task": "app.tasks.scheduler.get_active_organisation",
            "schedule": crontab(
                # hour= 1,
                minute="*/5"),
        }
    }
)