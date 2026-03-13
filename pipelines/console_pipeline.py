from core.log_i18n import tr
from core.logging_config import get_logger
from core.models import Item
from pipelines.base import BasePipeline

logger = get_logger("PIPELINE")


class ConsolePipeline(BasePipeline):
    def process_item(self, item: Item) -> Item:
        logger.info(tr("item={}", "数据项={}"), item.data)
        return item
