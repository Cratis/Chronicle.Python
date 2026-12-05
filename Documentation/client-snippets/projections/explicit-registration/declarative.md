```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, ProjectionBuilder, event_type, projection


@event_type
@dataclass
class StockReceived:
    sku: str
    quantity: int


@event_type
@dataclass
class StockPicked:
    sku: str
    quantity: int


@dataclass
class WarehouseStock:
    sku: str = ""
    quantity: int = 0


@projection(WarehouseStock)
class WarehouseStockProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(StockReceived).add("quantity", from_="quantity")
        builder.from_(StockPicked).subtract("quantity", from_="quantity")


async def register(store: EventStore, sku: str) -> WarehouseStock | None:
    await store.projections.register(WarehouseStockProjection())

    # The read model is now an ordinary read model; read it like any other.
    return await store.read_models.get_instance_by_key(WarehouseStock, sku)
```
