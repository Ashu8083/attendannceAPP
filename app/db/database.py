from collections.abc import AsyncGenerator
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import get_settings

settings = get_settings()

DATABASE_URL = settings.DATABASE_URL


def _build_async_db_config(raw_url: str) -> tuple[str, dict]:
    """Convert a sync PostgreSQL URL into an asyncpg-compatible URL and connect_args."""
    parsed = urlparse(raw_url)
    scheme = parsed.scheme
    if scheme in ("postgresql", "postgres", "postgresql+psycopg2"):
        scheme = "postgresql+asyncpg"

    query_params = parse_qs(parsed.query)
    connect_args: dict = {}

    ssl_modes = query_params.pop("sslmode", [])
    query_params.pop("channel_binding", None)
    if ssl_modes and ssl_modes[0] in ("require", "verify-ca", "verify-full"):
        connect_args["ssl"] = "require"

    clean_query = urlencode(query_params, doseq=True)
    async_url = urlunparse(parsed._replace(scheme=scheme, query=clean_query))
    return async_url, connect_args


ASYNC_DATABASE_URL, ASYNC_CONNECT_ARGS = _build_async_db_config(DATABASE_URL)

# Sync engine/session retained for Alembic migrations, Celery workers, and CLI seeders
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Async engine/session for FastAPI request handling
async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    connect_args=ASYNC_CONNECT_ARGS,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=30,
    pool_timeout=30,
    pool_recycle=300,
)
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as db:
        yield db
