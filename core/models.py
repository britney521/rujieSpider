from dataclasses import dataclass, field
import re
from typing import Any, Dict, Iterable, List, Optional

from lxml import etree, html

_CSS_ATTR_PATTERN = re.compile(r"^(.*)::attr\(([^)]+)\)\s*$")
_CSS_TEXT_PATTERN = re.compile(r"^(.*)::text\s*$")


def _selector_value_to_text(value: Any) -> str:
    if isinstance(value, etree._Element):
        return html.tostring(value, encoding="unicode")
    return str(value)


def _css_select(node: Any, query: str) -> List[Any]:
    attr_match = _CSS_ATTR_PATTERN.match(query)
    if attr_match:
        base = attr_match.group(1).strip() or "*"
        attr_name = attr_match.group(2).strip()
        values: List[Any] = []
        for elem in node.cssselect(base):
            attr_val = elem.get(attr_name)
            if attr_val is not None:
                values.append(attr_val)
        return values

    text_match = _CSS_TEXT_PATTERN.match(query)
    if text_match:
        base = text_match.group(1).strip() or "*"
        values = []
        for elem in node.cssselect(base):
            values.extend(elem.xpath("text()"))
        return values

    return list(node.cssselect(query))


class Selector:
    """Minimal node wrapper supporting xpath/css chaining."""

    def __init__(self, value: Any):
        self.value = value

    def xpath(self, query: str) -> "SelectorList":
        if isinstance(self.value, etree._Element):
            return SelectorList(self.value.xpath(query))
        return SelectorList(())

    def css(self, query: str) -> "SelectorList":
        if isinstance(self.value, etree._Element):
            return SelectorList(_css_select(self.value, query))
        return SelectorList(())

    def get(self, default: Optional[str] = None) -> Optional[str]:
        if self.value is None:
            return default
        return _selector_value_to_text(self.value)

    def getall(self) -> List[str]:
        val = self.get(default=None)
        return [] if val is None else [val]

    def extract(self) -> List[str]:
        return self.getall()

    def extract_first(self, default: Optional[str] = None) -> Optional[str]:
        return self.get(default=default)

    def re(self, pattern: str, flags: int = 0) -> List[str]:
        text = self.get(default="") or ""
        matches = re.findall(pattern, text, flags=flags)
        return _normalize_regex_matches(matches)

    def re_first(self, pattern: str, default: Optional[str] = None, flags: int = 0) -> Optional[str]:
        matches = self.re(pattern, flags=flags)
        if not matches:
            return default
        return matches[0]


class SelectorList:
    """Minimal selector result wrapper, similar to Scrapy SelectorList."""

    def __init__(self, values: Iterable[Any]):
        self._values = [v if isinstance(v, Selector) else Selector(v) for v in values]

    def __len__(self) -> int:
        return len(self._values)

    def __iter__(self):
        return iter(self._values)

    def __getitem__(self, index: int) -> Selector:
        return self._values[index]

    def xpath(self, query: str) -> "SelectorList":
        values: List[Selector] = []
        for selector in self._values:
            values.extend(selector.xpath(query)._values)
        return SelectorList(values)

    def css(self, query: str) -> "SelectorList":
        values: List[Selector] = []
        for selector in self._values:
            values.extend(selector.css(query)._values)
        return SelectorList(values)

    def get(self, default: Optional[str] = None) -> Optional[str]:
        if not self._values:
            return default
        return self._values[0].get(default=default)

    def getall(self) -> List[str]:
        return [v.get(default="") for v in self._values]

    def extract(self) -> List[str]:
        return self.getall()

    def extract_first(self, default: Optional[str] = None) -> Optional[str]:
        return self.get(default=default)

    def re(self, pattern: str, flags: int = 0) -> List[str]:
        results: List[str] = []
        for selector in self._values:
            results.extend(selector.re(pattern, flags=flags))
        return results

    def re_first(self, pattern: str, default: Optional[str] = None, flags: int = 0) -> Optional[str]:
        matches = self.re(pattern, flags=flags)
        if not matches:
            return default
        return matches[0]


def _normalize_regex_matches(matches: Iterable[Any]) -> List[str]:
    normalized: List[str] = []
    for match in matches:
        if isinstance(match, tuple):
            normalized.extend([str(part) for part in match if part is not None])
        else:
            normalized.append(str(match))
    return normalized

@dataclass
class Request:
    url: str
    callback: str = "parse"
    method: str = "GET"
    headers: Dict[str, str] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)
    timeout: int = 10


@dataclass
class Response:
    url: str
    status_code: int
    text: str
    request: Request
    meta: Dict[str, Any] = field(default_factory=dict)
    _html_tree: Any = field(default=None, init=False, repr=False, compare=False)

    def _ensure_html_tree(self):
        if self._html_tree is None:
            text = self.text if self.text is not None else ""
            if not text.strip():
                text = "<html></html>"
            self._html_tree = html.fromstring(text)
        return self._html_tree

    def xpath(self, query: str) -> SelectorList:
        tree = self._ensure_html_tree()
        return SelectorList(tree.xpath(query))

    def css(self, query: str) -> SelectorList:
        tree = self._ensure_html_tree()
        return SelectorList(_css_select(tree, query))


@dataclass
class Item:
    data: Dict[str, Any]
    source_url: Optional[str] = None
