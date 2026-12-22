"""Real clock and random source for the deployed handlers."""

from __future__ import annotations

import secrets
import time


class SystemClock:
    """Wall clock."""

    def now(self) -> float:
        """Return seconds since the epoch."""
        return time.time()


class SystemRandom:
    """Cryptographically secure random tokens."""

    def token(self, nbytes: int) -> str:
        """Return a URL-safe token built from ``nbytes`` random bytes."""
        return secrets.token_urlsafe(nbytes)
