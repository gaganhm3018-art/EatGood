"""
Simple in-memory sliding-window rate limiter for login attempts.

Keyed by (client_ip, normalized_email) so repeated wrong passwords from one
client are temporarily blocked with HTTP 429 Too Many Requests.

Note for students:
In a single-process local/demo app an in-memory dict is clean and zero-dependency.
In a multi-server production deployment, you would store these timestamps in Redis
so every server shares the same counters.
"""

from collections import defaultdict, deque
import math
import time
from threading import Lock

from app.config import get_settings


class LoginRateLimiter:
    def __init__(self) -> None:
        self._attempts: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: tuple[str, str], now: float, window: int) -> deque[float]:
        timestamps = self._attempts[key]
        cutoff = now - window
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        return timestamps

    def is_blocked(self, client_ip: str, email: str) -> tuple[bool, int]:
        """
        Check whether (client_ip, email) has reached the failed-attempt limit.
        Returns (blocked, retry_after_seconds).
        """
        settings = get_settings()
        max_attempts = settings.login_rate_limit_max_attempts
        window = settings.login_rate_limit_window_seconds
        key = (client_ip, email.strip().lower())
        now = time.monotonic()

        with self._lock:
            timestamps = self._prune(key, now, window)
            if len(timestamps) >= max_attempts:
                retry_after = max(1, math.ceil(window - (now - timestamps[0])))
                return True, retry_after
            return False, 0

    def record_failure(self, client_ip: str, email: str) -> None:
        """Record a failed login attempt for (client_ip, email)."""
        settings = get_settings()
        window = settings.login_rate_limit_window_seconds
        key = (client_ip, email.strip().lower())
        now = time.monotonic()

        with self._lock:
            timestamps = self._prune(key, now, window)
            timestamps.append(now)

    def reset(self, client_ip: str, email: str) -> None:
        """Clear failed attempts after a successful login."""
        key = (client_ip, email.strip().lower())
        with self._lock:
            self._attempts.pop(key, None)

    def clear_all(self) -> None:
        """Clear all rate-limit entries (useful between automated tests)."""
        with self._lock:
            self._attempts.clear()


login_rate_limiter = LoginRateLimiter()
