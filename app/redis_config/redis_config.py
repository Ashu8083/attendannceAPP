from redis.asyncio import Redis
from uuid import UUID



from app.core.config import settings
import  json

redis_client = Redis(host=settings.REDIS_HOST,
                     port =settings.REDIS_PORT,
                     db=settings.REDIS_DB,

                     decode_responses=True)


async def publish_payroll_task(
        organisation_id: UUID,
        month : int,
        year : int,
):

    task  = {
        "organisation_id" : organisation_id,
        "month" : month,
        "year" : year,
    }

    message_id = await redis_client.xadd(
        "payroll_tasks",
            task
        )

    return message_id