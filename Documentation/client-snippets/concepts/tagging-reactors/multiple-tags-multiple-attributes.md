```python
from dataclasses import dataclass
from typing import Protocol

from cratis_chronicle import EventContext, event_type, reactor, tag


@event_type
@dataclass
class TaggingReactorsProductStockChanged:
    product_id: str
    new_quantity: int


class TaggingReactorsInventoryApi(Protocol):
    async def update_stock(self, product_id: str, new_quantity: int) -> None: ...


@tag("Integration")
@tag("ExternalAPI")
@tag("Inventory")
@reactor
class TaggingReactorsInventorySyncReactor:
    def __init__(self, inventory_api: TaggingReactorsInventoryApi) -> None:
        self._inventory_api = inventory_api

    async def stock_changed(self, event: TaggingReactorsProductStockChanged, context: EventContext) -> None:
        await self._inventory_api.update_stock(event.product_id, event.new_quantity)
```
