```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer, tag


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


@dataclass
class FulfillmentTotals:
    count: int = 0
    total: Decimal = Decimal(0)


@tag("reporting", "premium")
@reducer(FulfillmentTotals)
class FulfillmentTotalsReducer:
    def placed(
        self, event: OrderPlaced, current: FulfillmentTotals | None, context: EventContext
    ) -> FulfillmentTotals | None:
        # @tag labels the reducer; the handler checks event metadata after delivery.
        if "premium" not in context.tags or context.event_source_type != "order":
            return current
        totals = current if current is not None else FulfillmentTotals()
        return FulfillmentTotals(totals.count + 1, totals.total + event.total_amount)
```
