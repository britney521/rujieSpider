# 模拟 core.models.Request 类
from core.scheduler import Scheduler


class Request:
    def __init__(self, method: str, url: str):
        self.method = method
        self.url = url


def test_scheduler_queue_and_dedup() -> None:
    scheduler = Scheduler()

    req1 = Request("GET", "https://example.com")
    req2 = Request("GET", "https://example.com")
    req3 = Request("POST", "https://example.com")

    assert scheduler.push(req1) is True
    assert scheduler.push(req2) is False
    assert scheduler.push(req2, force=True) is True
    assert scheduler.push(req3) is True

    assert scheduler.has_pending() is True
    assert scheduler.pop().url == "https://example.com"
    assert scheduler.pop().url == "https://example.com"
    assert scheduler.pop().url == "https://example.com"
    assert scheduler.pop() is None
    assert scheduler.has_pending() is False
