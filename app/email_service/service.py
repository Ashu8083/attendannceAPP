from fastapi_mail import FastMail, MessageSchema, MessageType

from app.core.logging_config import logger
from app.email_service.email_config import conf


class EmailService:
    async def send_otp(self, email: str, otp: str, name: str = "User"):
        logger.info(f"Sending OTP to user email {email}")
        message = MessageSchema(
            subject="OTP Verification",
            recipients=[email],
            template_body={
                "name": name,
                "otp": otp,
            },
            subtype=MessageType.html,
        )

        fm = FastMail(conf)
        try:
            await fm.send_message(
                message,
                template_name="otp.html",
            )
            logger.info("OTP sent successfully to user email")
        except Exception as e:
            logger.error(f"Error while sending OTP mail to {email}: {e}")

    async def send_test_email(self, recipient: str):
        message = MessageSchema(
            subject="FastAPI Mail Test",
            recipients=[recipient],
            template_body={
                "name": "Ashutosh",
                "otp": "123456",
            },
            subtype=MessageType.html,
        )
        fm = FastMail(conf)
        try:
            await fm.send_message(
                message,
                template_name="test.html",
            )
        except Exception as e:
            logger.error(f"Error while sending test mail to {recipient}: {e}")

    async def send_welcome_email(
        self,
        email: str,
        name: str = "User",
        login_url: str = "#",
    ):
        message = MessageSchema(
            subject="Welcome to Attendance Management System",
            recipients=[email],
            template_body={
                "name": name,
                "login_url": login_url,
            },
            subtype=MessageType.html,
        )
        fm = FastMail(conf)
        try:
            await fm.send_message(
                message,
                template_name="welcome.html",
            )
        except Exception as e:
            logger.error(f"Error while sending welcome mail to {email}: {e}")

    async def send_leave_request_email(
        self,
        email: str,
        name: str = "User",
        approved: bool = True,
        template_name: str | None = None,
    ):
        chosen_template = template_name or (
            "leaveapprove.html" if approved else "leaveReject.html"
        )
        subject = (
            "Leave Request Approved"
            if approved
            else "Leave Request Rejected"
        )
        message = MessageSchema(
            subject=subject,
            recipients=[email],
            template_body={
                "name": name,
            },
            subtype=MessageType.html,
        )
        fm = FastMail(conf)
        try:
            await fm.send_message(
                message,
                template_name=chosen_template,
            )
        except Exception as e:
            logger.error(f"Error while sending leave notification mail to {email}: {e}")


email_service = EmailService()