#!/usr/bin/env python3
"""
Generate spider scaffolding:
1) spiders/<name>_items.py
2) spiders/<name>_spider.py
3) register spider in spiders/registry.py

Usage:
    python3 tools/generate_spider.py news_site
    python3 tools/generate_spider.py news-site --force
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.logging_config import get_logger, setup_logging

SPIDERS_DIR = ROOT / "spiders"
REGISTRY_FILE = SPIDERS_DIR / "registry.py"

AUTO_IMPORT_BEGIN = "# >>> AUTO_IMPORTS"
AUTO_IMPORT_END = "# <<< AUTO_IMPORTS"
AUTO_REG_BEGIN = "# >>> AUTO_REGISTRY"
AUTO_REG_END = "# <<< AUTO_REGISTRY"

logger = get_logger("TOOL")


def normalize_name(raw: str) -> str:
    name = raw.strip().lower().replace("-", "_").replace(" ", "_")
    name = re.sub(r"[^a-z0-9_]+", "", name)
    name = re.sub(r"_+", "_", name).strip("_")
    if not name:
        raise ValueError("Spider name becomes empty after normalization")
    if name[0].isdigit():
        raise ValueError("Spider name must not start with digit")
    return name


def to_camel_case(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("_"))


def write_file(path: Path, content: str, force: bool, dry_run: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"File already exists: {path}. Use --force to overwrite.")
    if not dry_run:
        path.write_text(content, encoding="utf-8")


def build_items_content(spider_key: str, spider_class: str) -> str:
    return f"""OUTPUT_FIELD_SPECS = (
    ("id", "id"),
    ("title", "title"),
    ("url", "url"),
    ("status_code", "status_code"),
    ("error", "error"),
    ("_source_url", "source_url"),
    ("crawl_time", "crawl_time"),
    ("spider", "spider"),
)
"""


def build_spider_content(spider_key: str, spider_class: str) -> str:
    item_mod = f"spiders.{spider_key}_items"
    return f"""from core.models import Request, Response
from core.scraper import Spider
from items import make_item
from settings import REQUEST_TIMEOUT
from {item_mod} import OUTPUT_FIELD_SPECS


class {spider_class}Spider(Spider):
    name = "{spider_key}"
    mysql_table = "{spider_key}_items"
    output_field_specs = OUTPUT_FIELD_SPECS

    start_urls = []

    def start_requests(self):
        for url in self.start_urls:
            yield Request(url=url, callback="parse", timeout=REQUEST_TIMEOUT)

    def parse(self, response: Response):
        # TODO: replace with your extraction logic.
        yield make_item(
            data={{
                "id": None,
                "title": None,
                "url": response.url,
                "status_code": response.status_code,
                "error": response.meta.get("error"),
            }},
            source_url=response.url,
        )
"""


def update_registry(spider_key: str, spider_class: str, dry_run: bool) -> None:
    content = REGISTRY_FILE.read_text(encoding="utf-8")

    import_line = f"from spiders.{spider_key}_spider import {spider_class}Spider"
    reg_line = f"    {spider_class}Spider.name: {spider_class}Spider,"

    content = inject_between_markers(content, AUTO_IMPORT_BEGIN, AUTO_IMPORT_END, import_line)
    content = inject_between_markers(content, AUTO_REG_BEGIN, AUTO_REG_END, reg_line)
    if not dry_run:
        REGISTRY_FILE.write_text(content, encoding="utf-8")


def inject_between_markers(content: str, begin: str, end: str, new_line: str) -> str:
    if begin not in content or end not in content:
        raise RuntimeError(f"Registry markers missing: {begin} / {end}")

    start = content.index(begin) + len(begin)
    finish = content.index(end, start)
    block = content[start:finish]
    lines = [ln.rstrip() for ln in block.splitlines()]
    normalized = [ln for ln in lines if ln.strip()]
    if new_line in normalized:
        return content

    insert = "\n" + "\n".join(normalized + [new_line]) + "\n"
    return content[:start] + insert + content[finish:]


def main() -> None:
    setup_logging(level="INFO")
    parser = argparse.ArgumentParser(description="Generate spider scaffold files.")
    parser.add_argument("name", help="Spider key name, e.g. news_site or news-site")
    parser.add_argument("--force", action="store_true", help="Overwrite generated files if exist.")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing files.")
    args = parser.parse_args()

    spider_key = normalize_name(args.name)
    spider_class = to_camel_case(spider_key)

    items_file = SPIDERS_DIR / f"{spider_key}_items.py"
    spider_file = SPIDERS_DIR / f"{spider_key}_spider.py"

    write_file(items_file, build_items_content(spider_key, spider_class), force=args.force, dry_run=args.dry_run)
    write_file(spider_file, build_spider_content(spider_key, spider_class), force=args.force, dry_run=args.dry_run)
    update_registry(spider_key, spider_class, dry_run=args.dry_run)

    action = "preview" if args.dry_run else "generated"
    logger.info("{}: {}", action, items_file.relative_to(ROOT))
    logger.info("{}: {}", action, spider_file.relative_to(ROOT))
    logger.info(
        "{}: {}",
        "preview" if args.dry_run else "updated",
        REGISTRY_FILE.relative_to(ROOT),
    )
    logger.info("next: set SPIDER_NAME = '{}' in settings.py", spider_key)


if __name__ == "__main__":
    main()
