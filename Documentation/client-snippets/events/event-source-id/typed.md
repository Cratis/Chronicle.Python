```python
import uuid
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventStore, concept, event_type


# A strongly-typed domain concept
@concept
@dataclass(frozen=True)
class EventSourceIdCustomerId:
    value: uuid.UUID

    @staticmethod
    def new() -> "EventSourceIdCustomerId":
        return EventSourceIdCustomerId(uuid.uuid4())


@event_type
@dataclass
class EventSourceIdOrderPlaced:
    customer_id: EventSourceIdCustomerId
    total: Decimal


async def place_order(store: EventStore, total: Decimal) -> None:
    customer_id = EventSourceIdCustomerId.new()

    # There is no implicit conversion: pass the wrapped value as the event source id.
    await store.event_log.append(customer_id.value, EventSourceIdOrderPlaced(customer_id, total))
```
