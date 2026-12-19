import logging
import os
import secrets
from functools import lru_cache

from dotenv import load_dotenv

# Automated tests must stay hermetic even when a developer has a local .env.
if os.getenv("ENV", "development").strip().lower() != "test":
    load_dotenv()

logger = logging.getLogger(__name__)

_PLACEHOLDER_SECRETS = {
    "",
    "change-this-local-development-secret",
    "replace-with-a-long-random-local-secret",
    "replace-with-a-long-random-cryptographic-secret",
}
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)


class Settings:
    """Centralized application configuration loaded from environment variables."""

    def __init__(self) -> None:
        self.env: str = os.getenv("ENV", "development").strip().lower()
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./promisekeeper.db").strip()

        raw_jwt = os.getenv("JWT_SECRET", "").strip()
        if raw_jwt in _PLACEHOLDER_SECRETS:
            if self.env == "production":
                raise RuntimeError("JWT_SECRET must be set to a strong non-placeholder secret in production.")
            logger.warning("JWT_SECRET not configured; using an ephemeral per-process development secret.")
            self.jwt_secret = _EPHEMERAL_DEV_SECRET
        else:
            self.jwt_secret = raw_jwt

        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256").strip()
        self.jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
        self.cors_origins: list[str] = [o.strip() for o in raw_origins.split(",") if o.strip()]

        self.groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
        self.groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

        self.hindsight_api_key: str = os.getenv("HINDSIGHT_API_KEY", "").strip()
        self.hindsight_base_url: str = (
            os.getenv("HINDSIGHT_BASE_URL")
            or os.getenv("HINDSIGHT_API_URL")
            or "https://api.hindsight.ai"
        ).strip()
        self.hindsight_bank_id: str = os.getenv("HINDSIGHT_BANK_ID", "promisekeeper-customers").strip()

        self.ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "15.0"))
        self.ai_max_retries: int = max(0, int(os.getenv("AI_MAX_RETRIES", "2")))

        self.seed_demo_data: bool = os.getenv("SEED_DEMO_DATA", "true").strip().lower() in ("1", "true", "yes")

    @property
    def ai_configured(self) -> bool:
        return bool(self.groq_api_key and not self.groq_api_key.startswith("your_"))

    @property
    def hindsight_configured(self) -> bool:
        return bool(self.hindsight_api_key and not self.hindsight_api_key.startswith("your_"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
