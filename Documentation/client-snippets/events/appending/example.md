```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class OrderPlaced:
    customer_id: str
    total: Decimal


async def place_order(store: EventStore, order_id: str, customer_id: str, total: Decimal) -> None:
    result = await store.event_log.append(order_id, OrderPlaced(customer_id, total))

    if not result.is_success:
        # Decide whether to retry or surface a conflict to the caller.
        ...
```
