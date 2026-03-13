from collections import deque
from typing import Deque, Optional, Set

from core.models import Request


class Scheduler:
    """In-memory FIFO scheduler with URL-level de-duplication."""

    def __init__(self) -> None:
        self._queue: Deque[Request] = deque()
        self._seen: Set[str] = set()

    def _fingerprint(self, request: Request) -> str:
        return f"{request.method.upper()}::{request.url}"

    def push(self, request: Request, force: bool = False, with_queue: bool = True) -> bool:
        fp = self._fingerprint(request)
        if not force and fp in self._seen:
            return False
        if not force:
            self._seen.add(fp)
        if with_queue:
            self._queue.append(request)
        return True

    def pop(self) -> Optional[Request]:
        if not self._queue:
            return None
        return self._queue.popleft()

    def has_pending(self) -> bool:
        return bool(self._queue)
