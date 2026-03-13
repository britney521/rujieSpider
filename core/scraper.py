from typing import Generator, Iterable, Union

from core.models import Item, Request, Response


ParseResult = Union[Request, Item]


class Spider:
    name = "base_spider"
    start_urls = []
    output_field_specs = ()
    mysql_table = None

    def start_requests(self) -> Iterable[Request]:
        for url in self.start_urls:
            yield Request(url=url, callback="parse")

    def parse(self, response: Response) -> Generator[ParseResult, None, None]:
        raise NotImplementedError("Spider.parse must be implemented")

    def get_output_field_specs(self):
        return tuple(self.output_field_specs)

    def get_mysql_table(self):
        return self.mysql_table or self.name
