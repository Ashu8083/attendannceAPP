import asyncio

from app.email_service.service import EmailService


async def main() -> None:
    email_service = EmailService()
    await email_service.send_otp(
        email="test@gmail.com",
        otp="123456",
        name="Ashutosh",
    )


if __name__ == "__main__":
    asyncio.run(main())
