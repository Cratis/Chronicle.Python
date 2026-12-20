```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor, tag


@event_type
@dataclass
class ShipmentDispatched:
    tracking_number: str


@tag("notifications", "express")
@reactor
class ExpressShipmentNotifier:
    def dispatched(self, event: ShipmentDispatched, context: EventContext) -> None:
        # @tag labels the reactor; the handler checks event metadata after delivery.
        if "express" in context.tags and context.event_source_type == "shipment":
            self._notify(event.tracking_number)

    def _notify(self, tracking_number: str) -> None: ...
```
