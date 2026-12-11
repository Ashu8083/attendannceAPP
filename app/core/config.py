from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str

    MAIL_USERNAME: str
    MAIL_PASSWORD: str
    MAIL_FROM: str
    MAIL_PORT: int
    MAIL_SERVER: str
    MAIL_FROM_NAME: str
    MAIL_STARTTLS: bool
    MAIL_SSL_TLS: bool
    USE_CREDENTIALS: bool
    VALIDATE_CERTS: bool

    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_DB: int = 0
    REDIS_FACE_CACHE_DB: int = 2
    FACE_EMBEDDING_CACHE_TTL_SECONDS: int = 3600

    # Face biometric inference tuning (CPU default; flip FACE_USE_GPU=true when GPU is available)
    FACE_MODEL_NAME: str = "buffalo_l"
    FACE_ALLOWED_MODULES: str = "detection,recognition"
    FACE_DET_SIZE: int = 320
    FACE_USE_GPU: bool = False
    FACE_ONNX_INTRA_THREADS: int = 1
    FACE_ONNX_INTER_THREADS: int = 1
    FACE_MAX_CONCURRENT_INFERENCES: int = 2
    FACE_PREWARM_ON_STARTUP: bool = True

    # Nightly payroll execution window (local server timezone, [start_hour, end_hour))
    PAYROLL_WINDOW_ENABLED: bool = True
    PAYROLL_WINDOW_START_HOUR: int = 1
    PAYROLL_WINDOW_END_HOUR: int = 6
    PAYROLL_WINDOW_TIMEZONE: str = "Asia/Kolkata"

    CORS_ORIGINS: str = (
        "http://localhost:3000,http://localhost:5173,"
        "http://127.0.0.1:3000,http://127.0.0.1:5173"
    )

    @property
    def allowed_cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def face_allowed_modules_list(self) -> list[str] | None:
        modules = [m.strip() for m in self.FACE_ALLOWED_MODULES.split(",") if m.strip()]
        return modules or None

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


@lru_cache
def get_settings():
    return Settings()


settings = get_settings()
