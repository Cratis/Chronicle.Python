```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class GettingStateInventoryAdjusted:
    sku: str
    delta: int


@event_type
@dataclass
class GettingStateInventoryReserved:
    sku: str
    quantity: int


async def capture_for(store: EventStore, inventory_id: str) -> int:
    # Scopes the tail to a specific stream of inventory events.
    return await store.event_log.get_tail_sequence_number(
        event_source_id=inventory_id,
        event_types=[GettingStateInventoryAdjusted, GettingStateInventoryReserved],
    )
```
