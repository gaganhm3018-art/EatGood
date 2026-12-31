"""
Application configuration loaded strictly from environment variables.

Required in production (Vercel Dashboard -> Backend Project -> Environment Variables):
- DATABASE_URL : Hosted PostgreSQL URL (Neon). `postgres://` is auto-converted to `postgresql://`.
- JWT_SECRET   : Random secret used to sign JWT tokens.
- FRONTEND_URL : Exact deployed frontend origin allowed by CORS (e.g. https://eatgood.vercel.app).
- DEMO_MODE    : "true" or "false" (controls demo credentials & reset endpoint).

Local development:
- Values are loaded from backend/.env if present (never overrides already-set OS env vars).
- SQLite (`sqlite:///./eatgood.db`) is used ONLY as a local fallback when DATABASE_URL is unset.
"""

from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    """Convert env string like 'true'/'1'/'yes' into a Python bool."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _normalize_database_url(raw_url: str | None) -> str:
    """
    Normalize DATABASE_URL for SQLAlchemy:
    - If unset/blank: fall back to local SQLite for development only.
    - If starting with 'postgres://': convert to 'postgresql://' (Neon/Heroku compatibility).
    """
    url = (raw_url or "").strip()
    if not url:
        return "sqlite:///./eatgood.db"
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


class Settings:
    """Simple settings holder read from environment variables."""

    def __init__(self) -> None:
        # Database connection string (Neon PostgreSQL in prod, SQLite fallback locally)
        self.database_url: str = _normalize_database_url(os.getenv("DATABASE_URL"))

        # JWT signing secret — MUST come from env (no hardcoded default)
        secret = (os.getenv("JWT_SECRET") or "").strip()
        if not secret:
            raise RuntimeError(
                "JWT_SECRET is missing! Set JWT_SECRET in your environment "
                "(or in backend/.env for local development)."
            )
        self.secret_key: str = secret

        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        )

        # Single frontend origin allowed by CORS (strip trailing slash to avoid mismatch)
        raw_frontend_url = (os.getenv("FRONTEND_URL") or "").strip().rstrip("/")
        if not raw_frontend_url:
            raise RuntimeError(
                "FRONTEND_URL is missing! Set FRONTEND_URL to your frontend origin "
                "(e.g. https://your-app.vercel.app or http://localhost:5173 locally)."
            )
        self.frontend_url: str = raw_frontend_url

        # Demo mode flag (shows demo credentials & "Reset demo data" button when true)
        self.demo_mode: bool = _parse_bool(os.getenv("DEMO_MODE", "true"), default=True)

        # Login rate limiting settings (in-memory per server instance on serverless)
        self.login_rate_limit_max_attempts: int = int(
            os.getenv("LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "5")
        )
        self.login_rate_limit_window_seconds: int = int(
            os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "60")
        )

        # Configurable escalation thresholds
        self.escalation_days: int = int(os.getenv("ESCALATION_DAYS", "3"))
        self.escalation_grace_hours: int = int(os.getenv("ESCALATION_GRACE_HOURS", "24"))
        self.escalation_cluster_count: int = int(os.getenv("ESCALATION_CLUSTER_COUNT", "3"))
        self.escalation_cluster_days: int = int(os.getenv("ESCALATION_CLUSTER_DAYS", "7"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance so env vars are parsed once per process."""
    return Settings()
