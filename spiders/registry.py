from core.scraper import Spider
from spiders.douban_hot_movie_spider import DoubanHotMovieSpider
from spiders.example_spider import ExampleSpider
# >>> AUTO_IMPORTS
# <<< AUTO_IMPORTS


SPIDER_REGISTRY = {
    ExampleSpider.name: ExampleSpider,
    DoubanHotMovieSpider.name: DoubanHotMovieSpider,
    # >>> AUTO_REGISTRY
    # <<< AUTO_REGISTRY
}


def create_spider(spider_name: str) -> Spider:
    spider_cls = SPIDER_REGISTRY.get(spider_name)
    if spider_cls is None:
        available = ", ".join(sorted(SPIDER_REGISTRY))
        raise ValueError(f"Unknown spider '{spider_name}'. Available: {available}")
    return spider_cls()
