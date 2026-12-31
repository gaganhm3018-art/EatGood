"""
Security helpers:
1. bcrypt password hashing and verification.
2. Short-lived JWT creation and decoding (PyJWT, HS256).
3. Cryptographically random, human-friendly PG join code generator.
"""

from datetime import datetime, timedelta, timezone
import secrets
import bcrypt
import jwt
from jwt import InvalidTokenError

from app.config import get_settings

# Alphabet excludes look-alike characters (0, O, 1, I) so codes are easy to read aloud
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with a random salt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Safely check a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, role: str) -> str:
    """
    Create a short-lived signed JWT containing the user's ID ('sub') and role.
    Expiry is controlled by ACCESS_TOKEN_EXPIRE_MINUTES in .env.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT. Raises InvalidTokenError if expired or tampered."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )


def generate_pg_code() -> str:
    """Generate a unique-looking PG code such as 'EG-7K3M9P'."""
    random_part = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
    return f"EG-{random_part}"


def ensure_utc(dt: datetime | None) -> datetime | None:
    """
    SQLite returns naive datetimes even for DateTime(timezone=True) columns.
    Normalize naive values to UTC before comparing with datetime.now(timezone.utc).
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


__all__ = [
    "InvalidTokenError",
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
    "generate_pg_code",
    "ensure_utc",
]
