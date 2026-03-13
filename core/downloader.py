import asyncio
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest
from urllib.request import ProxyHandler, build_opener

from core.models import Request, Response


class Downloader:
    """Simple downloader based on urllib."""

    def __init__(self, disable_proxy: bool = True) -> None:
        self.disable_proxy = bool(disable_proxy)
        self._proxy_openers: Dict[str, Any] = {}
        self._direct_opener = build_opener(ProxyHandler({}))
        self._default_opener = build_opener()

    async def fetch(self, request: Request) -> Response:
        return await asyncio.to_thread(self.fetch_sync, request)

    @staticmethod
    def _get_header_case_insensitive(headers: Dict[str, str], name: str) -> Optional[str]:
        target = name.lower()
        for key, value in headers.items():
            if key.lower() == target:
                return str(value)
        return None

    @staticmethod
    def _proxy_mapping(proxy: str) -> Dict[str, str]:
        return {
            "http": proxy,
            "https": proxy,
        }

    def _get_opener(self, proxy: str):
        if proxy:
            opener = self._proxy_openers.get(proxy)
            if opener is None:
                opener = build_opener(ProxyHandler(self._proxy_mapping(proxy)))
                self._proxy_openers[proxy] = opener
            return opener
        if self.disable_proxy:
            return self._direct_opener
        return self._default_opener

    def fetch_sync(self, request: Request) -> Response:
        headers = dict(request.headers or {})
        if not self._get_header_case_insensitive(headers, "User-Agent"):
            headers["User-Agent"] = "MySpider/0.1"
        proxy = str((request.meta or {}).get("proxy", "")).strip()
        url_request = UrlRequest(
            request.url,
            method=request.method.upper(),
            headers=headers,
        )
        opener = self._get_opener(proxy)

        try:
            with opener.open(url_request, timeout=request.timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                status_code = resp.getcode() or 200
                return Response(
                    url=request.url,
                    status_code=status_code,
                    text=body,
                    request=request,
                    meta={"error": None, "proxy": proxy or None},
                )
        except HTTPError as exc:
            return Response(
                url=request.url,
                status_code=exc.code,
                text=exc.read().decode("utf-8", errors="replace"),
                request=request,
                meta={"error": f"HTTPError: {exc.reason}", "proxy": proxy or None},
            )
        except URLError as exc:
            return Response(
                url=request.url,
                status_code=0,
                text="",
                request=request,
                meta={"error": f"URLError: {exc.reason}", "proxy": proxy or None},
            )
