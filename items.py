from dataclasses import asdict, dataclass
from typing import Dict, Optional

from core.models import Item


@dataclass
class TypedItem:
    """Generic typed item base, similar to Scrapy item definition style."""

    def to_item(self, source_url: Optional[str] = None) -> Item:
        return Item(data=asdict(self), source_url=source_url)


def make_item(data: Dict, source_url: Optional[str] = None) -> Item:
    """Create a framework Item from a raw dict."""
    return Item(data=dict(data), source_url=source_url)
