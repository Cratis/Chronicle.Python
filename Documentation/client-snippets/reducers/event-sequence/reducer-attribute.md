```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class ShipmentDispatched:
    tracking_number: str
    carrier: str


@dataclass
class ShipmentSummary:
    tracking_number: str
    carrier: str
    dispatched_at: datetime | None


@reducer(ShipmentSummary, id="shipment-summary", event_sequence="fulfillment-events")
class ShipmentSummaryReducer:
    def dispatched(
        self,
        event: ShipmentDispatched,
        current: ShipmentSummary | None,
        context: EventContext,
    ) -> ShipmentSummary:
        return ShipmentSummary(event.tracking_number, event.carrier, context.occurred)
```
