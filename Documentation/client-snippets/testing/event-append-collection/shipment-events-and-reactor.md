```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class OrderPlaced:
    order_id: str


@event_type
@dataclass
class ShipmentScheduled:
    order_id: str


@reactor
class ShipmentReactor:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def order_placed(self, event: OrderPlaced, context: EventContext) -> None:
        result = await self._store.event_log.append(context.event_source_id, ShipmentScheduled(event.order_id))
        result.raise_if_failed()
```
