```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class ShipmentDispatched:
    tracking_number: str


@reactor(id="shipment-reactor", event_sequence="fulfillment-events")
class ShipmentReactor:
    async def shipment_dispatched(self, event: ShipmentDispatched, context: EventContext) -> None:
        await self._notify_carrier(event.tracking_number)

    async def _notify_carrier(self, tracking_number: str) -> None: ...
```
