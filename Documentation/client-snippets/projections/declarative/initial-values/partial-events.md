```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class InitialValuesStockReceived:
    quantity: int


@event_type
@dataclass
class InitialValuesStockReserved:
    quantity: int


@dataclass
class InitialValuesInventoryItem:
    current_stock: int = 0
    reserved_stock: int = 0
    last_updated: datetime = datetime(1970, 1, 1)
    minimum_level: int = 10
    maximum_level: int = 1000
    reorder_point: int = 20


@projection(InitialValuesInventoryItem)
class InitialValuesInventoryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # The stock events carry only quantities; the levels keep their initial values.
        (
            builder.from_(InitialValuesStockReceived)
            .add("current_stock", from_="quantity")
            .set("last_updated", from_context="occurred")
        )
        (
            builder.from_(InitialValuesStockReserved)
            .add("reserved_stock", from_="quantity")
            .set("last_updated", from_context="occurred")
        )
```
