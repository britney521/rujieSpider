import json
from json import JSONDecodeError
from urllib.parse import urlencode

from core.models import Request, Response
from core.scraper import Spider
from items import make_item
from settings import REQUEST_TIMEOUT
from spiders.douban_hot_movie_items import OUTPUT_FIELD_SPECS


class DoubanHotMovieSpider(Spider):
    name = "douban_hot_movie"
    mysql_table = "douban_hot_movies"
    output_field_specs = OUTPUT_FIELD_SPECS

    api_endpoint = "https://m.douban.com/rexxar/api/v2/subject/recent_hot/movie"
    api_category = "热门"
    api_type = "全部"
    api_start = 0
    api_limit = 20
    api_page_count = 10
    api_headers = {
        "accept": "application/json, text/plain, */*",
        "origin": "https://movie.douban.com",
        "referer": (
            "https://movie.douban.com/explore?"
            "support_type=movie&is_all=false&category=%E7%83%AD%E9%97%A8&type=%E5%85%A8%E9%83%A8"
        ),
        "user-agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/128.0.0.0 Safari/537.36"
        ),
    }

    def start_requests(self):
        for page_index in range(self.api_page_count):
            start = self.api_start + page_index * self.api_limit
            params = {
                "start": start,
                "limit": self.api_limit,
                "category": self.api_category,
                "type": self.api_type,
            }
            url = f"{self.api_endpoint}?{urlencode(params)}"
            meta = {"page": page_index + 1, "start": start}
            yield Request(
                url=url,
                callback="parse",
                timeout=REQUEST_TIMEOUT,
                headers=dict(self.api_headers),
                meta=meta,
            )

    def parse(self, response: Response):
        page = response.request.meta.get("page")
        start = response.request.meta.get("start")
        retry_times = int(response.request.meta.get("retry_times", 0))
        error = response.meta.get("error")

        if response.status_code != 200 or error:
            yield make_item(
                data={
                    "page": page,
                    "start": start,
                    "status_code": response.status_code,
                    "retry_times": retry_times,
                    "error": error or "non-200 response",
                    "request_url": response.url,
                },
                source_url=response.url,
            )
            return

        try:
            payload = json.loads(response.text)
        except JSONDecodeError as exc:
            yield make_item(
                data={
                    "page": page,
                    "start": start,
                    "status_code": response.status_code,
                    "retry_times": retry_times,
                    "error": f"json decode failed: {exc}",
                    "request_url": response.url,
                },
                source_url=response.url,
            )
            return

        for movie in payload.get("items", []):
            rating = movie.get("rating") or {}
            pic = movie.get("pic") or {}
            yield make_item(
                data={
                    "movie_id": movie.get("id"),
                    "title": movie.get("title"),
                    "rating": rating.get("value"),
                    "rating_count": rating.get("count"),
                    "star_count": rating.get("star_count"),
                    "card_subtitle": movie.get("card_subtitle"),
                    "is_new": movie.get("is_new"),
                    "movie_type": movie.get("type"),
                    "uri": movie.get("uri"),
                    "cover_normal": pic.get("normal"),
                    "cover_large": pic.get("large"),
                    "api_category": payload.get("category"),
                    "api_type": payload.get("type"),
                    "page": page,
                    "start": start,
                    "status_code": response.status_code,
                    "retry_times": retry_times,
                    "error": error,
                    "request_url": response.url,
                },
                source_url=response.url,
            )
