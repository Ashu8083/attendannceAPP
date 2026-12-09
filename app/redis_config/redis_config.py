from uuid import UUID

from redis.asyncio import Redis

from app.core.config import settings

redis_client = Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    decode_responses=True,
)


async def publish_payroll_task(
    organisation_id: UUID,
    month: int,
    year: int,
):
    task = {
        "organisation_id": str(organisation_id),
        "month": month,
        "year": year,
    }
    return await redis_client.xadd("payroll_tasks", task)


async def close_redis_client() -> None:
    await redis_client.aclose()
