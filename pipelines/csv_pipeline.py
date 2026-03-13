import csv
from pathlib import Path
from typing import Iterable, List, Sequence

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Item
from pipelines.base import BasePipeline
from pipelines.field_mapper import FieldSpec, field_spec_targets, item_to_record

logger = get_logger("PIPELINE")


class CSVPipeline(BasePipeline):
    def __init__(
        self,
        output_file: str = "data/items.csv",
        overwrite: bool = True,
        fieldnames: Iterable[str] = (),
        field_specs: Sequence[FieldSpec] = (),
    ) -> None:
        self.output_path = Path(output_file)
        self.field_specs = list(field_specs)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        default_fieldnames = [
            "url",
            "status_code",
            "title",
            "retry_times",
            "error",
            "_source_url",
            "crawl_time",
            "spider",
        ]
        self.fieldnames: List[str] = list(fieldnames)
        if not self.fieldnames and self.field_specs:
            self.fieldnames = field_spec_targets(self.field_specs)
        if not self.fieldnames:
            self.fieldnames = default_fieldnames

        file_exists = self.output_path.exists()
        if overwrite:
            self.output_path.write_text("", encoding="utf-8")
            file_exists = False
            logger.info(
                tr("csv reset file={}", "csv 已重置 file={}"),
                self.output_path,
            )

        if not file_exists:
            with self.output_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=self.fieldnames, extrasaction="ignore")
                writer.writeheader()

    def process_item(self, item: Item) -> Item:
        record = item_to_record(item, self.field_specs)
        with self.output_path.open("a", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=self.fieldnames, extrasaction="ignore")
            writer.writerow(record)
        return item
