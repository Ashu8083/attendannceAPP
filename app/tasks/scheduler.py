from datetime import datetime

from app.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=5,
    name="app.tasks.scheduler.check_due_payroll"

)
def check_due_payroll():
    current_time = datetime.now()
    print(
        f"Payroll scheduler executed at: {current_time}"
    )

    return {
        "status": "success",
        "message": "Payroll scheduler executed"
    }


@celery_app.af

@celery_app.task
def test_background_task(name: str):

    print(f"Background task started for {name}")

    return {
        "status": "completed",
        "name": name
    }