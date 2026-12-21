```python
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reducer


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


@dataclass
class PremiumFulfillmentTotals:
    count: int = 0
    total: Decimal = Decimal(0)


async def place_premium_order(store: EventStore, total_amount: Decimal) -> None:
    result = await store.event_log.append(
        uuid4(),
        OrderPlaced(total_amount),
        tags=["premium"],
        event_source_type="order",
        event_stream_type="fulfillment",
    )
    result.raise_if_failed()


@reducer(PremiumFulfillmentTotals)
class PremiumFulfillmentTotalsReducer:
    def placed(
        self, event: OrderPlaced, current: PremiumFulfillmentTotals | None, context: EventContext
    ) -> PremiumFulfillmentTotals | None:
        # Python checks all three conditions after delivery.
        if (
            "premium" not in context.tags
            or context.event_source_type != "order"
            or context.event_stream_type != "fulfillment"
        ):
            return current
        totals = current if current is not None else PremiumFulfillmentTotals()
        return PremiumFulfillmentTotals(totals.count + 1, totals.total + event.total_amount)
```
