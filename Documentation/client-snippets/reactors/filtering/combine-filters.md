```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class ShipmentDispatched:
    tracking_number: str


async def dispatch(store: EventStore, tracking_number: str) -> None:
    result = await store.event_log.append(
        uuid4(),
        ShipmentDispatched(tracking_number),
        tags=["express"],
        event_source_type="shipment",
        event_stream_type="logistics",
    )
    result.raise_if_failed()


@reactor
class ExpressShipmentNotifier:
    def dispatched(self, event: ShipmentDispatched, context: EventContext) -> None:
        # Python checks all three conditions after delivery.
        if (
            "express" in context.tags
            and context.event_source_type == "shipment"
            and context.event_stream_type == "logistics"
        ):
            self._notify(event.tracking_number)

    def _notify(self, tracking_number: str) -> None: ...
```
