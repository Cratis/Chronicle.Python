```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reducer


@event_type
@dataclass
class FilterByStreamTypeShipmentSent:
    shipping_cost: Decimal


@dataclass
class ShippingTotals:
    shipping_cost: Decimal


@reducer(ShippingTotals)
class ShippingTotalsReducer:
    def sent(
        self, event: FilterByStreamTypeShipmentSent, current: ShippingTotals | None, context: EventContext
    ) -> ShippingTotals | None:
        # Python checks the stream type in the handler, not at delivery.
        if context.event_stream_type != "shipping":
            return current
        return ShippingTotals((current.shipping_cost if current else Decimal(0)) + event.shipping_cost)


async def send_shipment(log: EventSequence, order_id: str, shipping_cost: Decimal) -> AppendResult:
    return await log.append(order_id, FilterByStreamTypeShipmentSent(shipping_cost), event_stream_type="shipping")
```
