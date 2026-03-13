from core.models import Item


class BasePipeline:
    def process_item(self, item: Item) -> Item:
        return item
