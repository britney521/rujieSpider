import asyncio
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest
from urllib.request import ProxyHandler, build_opener

from core.models import Request, Response


class Downloader:
    """Simple downloader based on urllib."""

    def __init__(self, disable_proxy: bool = True) -> None:
        if disable_proxy:
            self._opener = build_opener(ProxyHandler({}))
        else:
            self._opener = build_opener()

    async def fetch(self, request: Request) -> Response:
        return await asyncio.to_thread(self.fetch_sync, request)

    def fetch_sync(self, request: Request) -> Response:
        headers = request.headers or {"User-Agent": "MySpider/0.1"}
        url_request = UrlRequest(
            request.url,
            method=request.method.upper(),
            headers=headers,
        )

        try:
            with self._opener.open(url_request, timeout=request.timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                status_code = resp.getcode() or 200
                return Response(
                    url=request.url,
                    status_code=status_code,
                    text=body,
                    request=request,
                    meta={"error": None},
                )
        except HTTPError as exc:
            return Response(
                url=request.url,
                status_code=exc.code,
                text=exc.read().decode("utf-8", errors="replace"),
                request=request,
                meta={"error": f"HTTPError: {exc.reason}"},
            )
        except URLError as exc:
            return Response(
                url=request.url,
                status_code=0,
                text="",
                request=request,
                meta={"error": f"URLError: {exc.reason}"},
            )
