import random
from typing import Iterable, List, Optional

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Request
from middlewares.base import BaseMiddleware

logger = get_logger("MIDDLEWARE")


DEFAULT_USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
)


class RandomIdentityMiddleware(BaseMiddleware):
    """Rotate User-Agent and proxy from pools before each request."""

    def __init__(
        self,
        enabled: bool = True,
        rotate_user_agent: bool = True,
        user_agents: Optional[Iterable[str]] = None,
        force_replace_user_agent: bool = False,
        rotate_proxy: bool = False,
        proxies: Optional[Iterable[str]] = None,
        preserve_existing_proxy: bool = True,
    ) -> None:
        self.enabled = bool(enabled)
        self.rotate_user_agent = bool(rotate_user_agent)
        self.force_replace_user_agent = bool(force_replace_user_agent)
        self.rotate_proxy = bool(rotate_proxy)
        self.preserve_existing_proxy = bool(preserve_existing_proxy)
        self._user_agents = self._normalize_values(user_agents or DEFAULT_USER_AGENTS)
        self._proxies = self._normalize_values(proxies or ())

        if self.rotate_user_agent and not self._user_agents:
            logger.warning(
                tr(
                    "random_identity rotate_user_agent=true but user_agents is empty",
                    "random_identity rotate_user_agent=true 但 user_agents 为空",
                )
            )
        if self.rotate_proxy and not self._proxies:
            logger.warning(
                tr(
                    "random_identity rotate_proxy=true but proxies is empty",
                    "random_identity rotate_proxy=true 但 proxies 为空",
                )
            )

    @staticmethod
    def _normalize_values(values: Iterable[str]) -> List[str]:
        normalized: List[str] = []
        for value in values:
            text = str(value).strip()
            if text:
                normalized.append(text)
        return normalized

    @staticmethod
    def _get_header_case_insensitive(headers: dict, name: str) -> Optional[str]:
        target = name.lower()
        for key, value in headers.items():
            if key.lower() == target:
                return str(value)
        return None

    @staticmethod
    def _set_header_case_insensitive(headers: dict, name: str, value: str) -> None:
        target = name.lower()
        to_delete = [key for key in headers.keys() if key.lower() == target]
        for key in to_delete:
            del headers[key]
        headers[name] = value

    def process_request(self, request: Request) -> Request:
        if not self.enabled:
            return request

        headers = dict(request.headers or {})
        meta = dict(request.meta or {})

        if self.rotate_user_agent and self._user_agents:
            current_ua = (self._get_header_case_insensitive(headers, "User-Agent") or "").strip()
            if self.force_replace_user_agent or not current_ua:
                user_agent = random.choice(self._user_agents)
                self._set_header_case_insensitive(headers, "User-Agent", user_agent)

        if self.rotate_proxy and self._proxies:
            current_proxy = str(meta.get("proxy", "")).strip()
            if not current_proxy or not self.preserve_existing_proxy:
                meta["proxy"] = random.choice(self._proxies)

        return Request(
            url=request.url,
            callback=request.callback,
            method=request.method,
            headers=headers,
            meta=meta,
            timeout=request.timeout,
        )
