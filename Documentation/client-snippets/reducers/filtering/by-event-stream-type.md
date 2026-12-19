```python
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reducer


@event_type
@dataclass
class ShipmentSent:
    shipping_cost: Decimal


@dataclass
class ShippingTotals:
    count: int = 0
    total_cost: Decimal = Decimal(0)


async def send_shipment(store: EventStore, shipping_cost: Decimal) -> None:
    result = await store.event_log.append(uuid4(), ShipmentSent(shipping_cost), event_stream_type="shipping")
    result.raise_if_failed()


@reducer(ShippingTotals)
class ShippingTotalsReducer:
    def sent(
        self, event: ShipmentSent, current: ShippingTotals | None, context: EventContext
    ) -> ShippingTotals | None:
        # Python receives nonmatching events too; leave the state unchanged for those events.
        if context.event_stream_type != "shipping":
            return current
        totals = current if current is not None else ShippingTotals()
        return ShippingTotals(totals.count + 1, totals.total_cost + event.shipping_cost)
```
