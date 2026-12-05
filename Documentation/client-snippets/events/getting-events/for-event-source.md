```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendedEvent, EventStore, event_type


@event_type
@dataclass
class GettingEventsOrderPlaced:
    order_id: str
    total: Decimal


@event_type
@dataclass
class GettingEventsOrderCancelled:
    order_id: str
    reason: str


async def get_order_events(store: EventStore, order_id: str) -> list[AppendedEvent]:
    # Filters the timeline to only the order events you care about.
    return await store.event_log.get_for_event_source_id(
        order_id, event_types=[GettingEventsOrderPlaced, GettingEventsOrderCancelled]
    )
```
