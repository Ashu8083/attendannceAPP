import json
import logging
from uuid import UUID

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger("fastapi")

redis_client = Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=getattr(settings, "REDIS_DB", 0),
    decode_responses=True,
)

face_cache_client = Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=getattr(settings, "REDIS_FACE_CACHE_DB", 2),
    decode_responses=True,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)


class FaceEmbeddingCache:
    """Fail-open Redis cache for stored 512-D employee face embeddings."""

    KEY_PREFIX = "face:emb:"

    def __init__(self, client: Redis | None = None):
        self.client = client or face_cache_client

    @classmethod
    def _key(cls, employee_id: UUID) -> str:
        return f"{cls.KEY_PREFIX}{employee_id}"

    async def get_embedding(self, employee_id: UUID) -> list[float] | None:
        try:
            raw = await self.client.get(self._key(employee_id))
            if not raw:
                return None
            parsed = json.loads(raw)
            if isinstance(parsed, list) and parsed:
                return [float(val) for val in parsed]
            return None
        except Exception as exc:
            logger.warning("Redis face cache read failed for %s: %s", employee_id, exc)
            return None

    async def set_embedding(self, employee_id: UUID, embedding: list[float]) -> None:
        if not embedding:
            return
        try:
            ttl = max(1, getattr(settings, "FACE_EMBEDDING_CACHE_TTL_SECONDS", 3600))
            await self.client.set(
                self._key(employee_id),
                json.dumps(embedding),
                ex=ttl,
            )
        except Exception as exc:
            logger.warning("Redis face cache write failed for %s: %s", employee_id, exc)

    async def invalidate_embedding(self, employee_id: UUID) -> None:
        try:
            await self.client.delete(self._key(employee_id))
        except Exception as exc:
            logger.warning("Redis face cache delete failed for %s: %s", employee_id, exc)


face_embedding_cache = FaceEmbeddingCache()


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
    await face_cache_client.aclose()
