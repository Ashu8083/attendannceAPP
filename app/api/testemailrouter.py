# app/email_service/router.py

from fastapi import APIRouter

from app.email_service.service import EmailService

router_email = APIRouter(prefix="/email_service", tags=["Email"])

email_service = EmailService()


@router_email.get("/test")
async def test_email():

    await email_service.send_test_email(
        "your_email@gmail.com"
    )

    return {"message": "Email sent successfully"}