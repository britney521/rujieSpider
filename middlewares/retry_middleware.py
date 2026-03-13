import asyncio

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Request, Response
from middlewares.base import BaseMiddleware

logger = get_logger("MIDDLEWARE")


class RetryMiddleware(BaseMiddleware):
    def __init__(
        self,
        max_retries: int = 2,
        base_delay: float = 0.2,
        retry_statuses: tuple = (0, 429, 500, 502, 503, 504),
    ) -> None:
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.retry_statuses = set(retry_statuses)

    async def process_response(self, response: Response):
        request = response.request
        retry_times = int(request.meta.get("retry_times", 0))
        should_retry = bool(response.meta.get("error")) or response.status_code in self.retry_statuses

        if not should_retry:
            return response
        if retry_times >= self.max_retries:
            logger.warning(
                tr(
                    "retry give_up url={} retry_times={} status={}",
                    "重试放弃 url={} 重试次数={} 状态码={}",
                ),
                request.url,
                retry_times,
                response.status_code,
            )
            return response

        delay = self.base_delay * (2 ** retry_times)
        next_retry = retry_times + 1
        logger.info(
            tr(
                "retrying url={} attempt={}/{} sleep={:.2f}s",
                "执行重试 url={} 次数={}/{} 等待={:.2f}s",
            ),
            request.url,
            next_retry,
            self.max_retries,
            delay,
        )
        # Use async sleep to avoid blocking the event loop.
        await asyncio.sleep(delay)

        new_meta = dict(request.meta)
        new_meta["retry_times"] = next_retry
        new_meta["last_error"] = response.meta.get("error")
        return Request(
            url=request.url,
            callback=request.callback,
            method=request.method,
            headers=dict(request.headers),
            meta=new_meta,
            timeout=request.timeout,
        )
