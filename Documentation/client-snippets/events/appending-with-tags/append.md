```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventStore, event_type


@event_type
@dataclass
class TaggedOrderPlaced:
    customer_id: str
    total: Decimal


async def place_order(store: EventStore, order_id: str, customer_id: str, total: Decimal) -> AppendResult:
    return await store.event_log.append(
        order_id,
        TaggedOrderPlaced(customer_id, total),
        tags=["checkout", "priority"],
    )
```
