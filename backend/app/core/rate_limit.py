"""In-memory login rate limiter.

Known limitation:
This rate limiter tracks attempts in local process memory. In multi-worker
or distributed container deployments, memory state is not shared across
instances, so limits apply per worker process. A production deployment
would back this with a centralized store such as Redis.
"""

import time
from collections import defaultdict

from app.core.errors import AppError


class LoginRateLimiter:
    """Tracks login attempts per client key with a sliding window."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        # Discard expired timestamps
        timestamps = [t for t in self._attempts[key] if t > cutoff]
        if len(timestamps) >= self.max_attempts:
            self._attempts[key] = timestamps
            raise AppError(
                code="TOO_MANY_REQUESTS",
                message="Too many login attempts. Please try again later.",
                status_code=429,
            )
        timestamps.append(now)
        self._attempts[key] = timestamps

    def reset(self) -> None:
        self._attempts.clear()


login_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60)
