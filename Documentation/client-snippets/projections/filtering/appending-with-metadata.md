```python
import uuid
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class FilteringWithReactorOrderPlaced:
    customer_id: str
    total_amount: Decimal


async def append_orders(store: EventStore, customer_id: str) -> None:
    # Appends to all observers - no extra metadata
    await store.event_log.append(uuid.uuid4(), FilteringWithReactorOrderPlaced(customer_id, Decimal("42")))

    # Appends to all observers; additionally dispatched to observers filtering on "premium"
    await store.event_log.append(
        uuid.uuid4(), FilteringWithReactorOrderPlaced(customer_id, Decimal("299")), tags=["premium"]
    )

    # Appends with stream type; dispatched to observers filtering on "wholesale" stream type
    await store.event_log.append(
        uuid.uuid4(), FilteringWithReactorOrderPlaced(customer_id, Decimal("1500")), event_stream_type="wholesale"
    )
```
