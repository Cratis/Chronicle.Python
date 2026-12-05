```python
import uuid
from dataclasses import dataclass

from cratis_chronicle import event_type, reducer


@event_type
@dataclass
class ItemAdded:
    item_id: uuid.UUID
    name: str


@dataclass
class Item:
    item_id: uuid.UUID
    name: str


@dataclass
class ItemList:
    items: list[Item]


@reducer(ItemList)
class ItemListReducer:
    def item_added(self, event: ItemAdded, current: ItemList | None) -> ItemList:
        # Copy rather than mutate current.items directly: it may still be referenced elsewhere
        items = [*(current.items if current else []), Item(event.item_id, event.name)]
        return ItemList(items)
```
