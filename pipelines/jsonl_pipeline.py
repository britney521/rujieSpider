import json
from pathlib import Path
from typing import Sequence

from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Item
from pipelines.base import BasePipeline
from pipelines.field_mapper import FieldSpec, item_to_record

logger = get_logger("PIPELINE")


class JSONLPipeline(BasePipeline):
    def __init__(
        self,
        output_file: str = "data/items.jsonl",
        overwrite: bool = True,
        field_specs: Sequence[FieldSpec] = (),
    ) -> None:
        self.output_path = Path(output_file)
        self.field_specs = list(field_specs)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        if overwrite:
            self.output_path.write_text("", encoding="utf-8")
            logger.info(
                tr("jsonl reset file={}", "jsonl 已重置 file={}"),
                self.output_path,
            )
        else:
            self.output_path.touch(exist_ok=True)

    def process_item(self, item: Item) -> Item:
        record = item_to_record(item, self.field_specs)
        with self.output_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return item
