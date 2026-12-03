"""
services/health.py
HealthService, the readiness check behind the offline indicator.

The frontend polls this a few times a minute to decide whether to show the
offline banner of Phase 6. A real API call on every poll would waste quota and
add latency, so reachability is tested by opening a TCP connection to each
provider host. That is enough to detect a dropped internet connection, which is
what the banner is for, and it costs nothing against the API limits.

Results are cached for a few seconds so rapid polling does not open a new
socket every time.
"""
import asyncio
import socket
import time

from sqlalchemy import text

GEMINI_HOST = "generativelanguage.googleapis.com"
GROQ_HOST = "api.groq.com"
PROBE_TIMEOUT_SECONDS = 2.0
CACHE_SECONDS = 5.0


def _can_reach(host: str, port: int = 443, timeout: float = PROBE_TIMEOUT_SECONDS) -> bool:
    """True when a TCP connection to the host succeeds within the timeout."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


class HealthService:
    """Reports whether the database, the model and the cloud services are usable."""

    def __init__(self, predictor):
        self._predictor = predictor
        self._cache: dict | None = None
        self._cached_at = 0.0

    def _check_database(self, db) -> bool:
        try:
            db.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def _check_cloud(self) -> dict:
        """Probe both provider hosts at the same time, using the cache if fresh."""
        if self._cache and (time.monotonic() - self._cached_at) < CACHE_SECONDS:
            return self._cache

        gemini_ok, groq_ok = await asyncio.gather(
            asyncio.to_thread(_can_reach, GEMINI_HOST),
            asyncio.to_thread(_can_reach, GROQ_HOST),
        )
        self._cache = {"gemini": gemini_ok, "groq": groq_ok}
        self._cached_at = time.monotonic()
        return self._cache

    async def report(self, db) -> dict:
        """Build the full status payload.

        The model entry is the important one: while it is up, triage keeps
        working even if every other entry is down.
        """
        cloud = await self._check_cloud()
        database_ok = self._check_database(db)
        model_ok = self._predictor is not None

        return {
            "status": "ok" if (model_ok and database_ok) else "degraded",
            "model": model_ok,
            "database": database_ok,
            "gemini": cloud["gemini"],
            "groq": cloud["groq"],
            "offline_mode": not (cloud["gemini"] or cloud["groq"]),
            "features": self._predictor.feature_count if model_ok else 0,
        }
