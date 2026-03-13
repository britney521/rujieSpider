from pathlib import Path

from core.models import Item, Request, Response
from core.scraper import Spider
from settings import REQUEST_TIMEOUT


class ExampleSpider(Spider):
    name = "example"
    _demo_file = Path(__file__).resolve().parent.parent / "templates" / "example_page.html"
    _missing_file = Path(__file__).resolve().parent.parent / "templates" / "missing_page.html"
    start_urls = [_missing_file.as_uri(), _demo_file.as_uri()]

    def start_requests(self):
        for url in self.start_urls:
            yield Request(url=url, callback="parse", timeout=REQUEST_TIMEOUT)

    def parse(self, response: Response):
        title = (response.css("title::text").get(default="") or "").strip()
        stage_label = response.css("h1::text").re_first(r"stage\\s*(\\d+)", default="")
        retry_times = int(response.request.meta.get("retry_times", 0))
        yield Item(
            data={
                "url": response.url,
                "status_code": response.status_code,
                "title": title,
                "stage_label": stage_label,
                "retry_times": retry_times,
                "error": response.meta.get("error"),
            },
            source_url=response.url,
        )
