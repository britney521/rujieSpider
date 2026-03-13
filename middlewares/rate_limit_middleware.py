import asyncio
import time
from typing import Dict
from urllib.parse import urlparse

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Request
from middlewares.base import BaseMiddleware

logger = get_logger("MIDDLEWARE")


class RateLimitMiddleware(BaseMiddleware):
    """Per-domain fixed interval limiter."""

    def __init__(self, interval_seconds: float = 0.2) -> None:
        self.interval_seconds = max(0.0, interval_seconds)
        self._last_request_at: Dict[str, float] = {}

    def _domain_key(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme == "file":
            return "local-file"
        return parsed.netloc or "unknown"

    async def process_request(self, request: Request):
        if self.interval_seconds <= 0:
            return request

        key = self._domain_key(request.url)
        now = time.monotonic()
        last_at = self._last_request_at.get(key)
        if last_at is None:
            self._last_request_at[key] = now
            return request

        elapsed = now - last_at
        wait_seconds = self.interval_seconds - elapsed
        if wait_seconds > 0:
            logger.debug(
                tr("rate_limit domain={} sleep={:.2f}s", "限速 domain={} 等待={:.2f}s"),
                key,
                wait_seconds,
            )
            # Use async sleep to avoid blocking the event loop.
            await asyncio.sleep(wait_seconds)

        self._last_request_at[key] = time.monotonic()
        return request
