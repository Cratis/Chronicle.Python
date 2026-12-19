```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


@dataclass
class FastTrackOrderTotals:
    count: int


@reducer(FastTrackOrderTotals)
class FastTrackOrderTotalsReducer:
    def placed(
        self, event: OrderPlaced, current: FastTrackOrderTotals | None, context: EventContext
    ) -> FastTrackOrderTotals | None:
        # Python checks for either tag after the event is delivered.
        if "priority" not in context.tags and "express" not in context.tags:
            return current
        count = current.count if current else 0
        return FastTrackOrderTotals(count + 1)
```
