```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type, from_event, reactor


@event_type
@dataclass
class ReactorOrderPlaced:
    customer_id: str


@event_type
@dataclass
class ReactorOrderLineAdded:
    order_id: str


@from_event(ReactorOrderPlaced)
@dataclass
class ReactorOrder:
    customer_id: str = ""


@reactor
class OrderLineProcessingReactor:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def order_line_added(self, event: ReactorOrderLineAdded) -> None:
        # Look up the order by the event's order ID, not the line's event source ID.
        order = await self._store.read_models.get_instance_by_key(ReactorOrder, event.order_id)
        if order is None:
            raise LookupError(f"Order {event.order_id} is not available")
        await self._process_line(event, order)

    async def _process_line(self, event: ReactorOrderLineAdded, order: ReactorOrder) -> None: ...
```
