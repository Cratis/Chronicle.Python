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
class PriorityOrderTotals:
    count: int = 0
    total: Decimal = Decimal(0)


async def place_priority_order(store: EventStore, total_amount: Decimal) -> None:
    result = await store.event_log.append(uuid4(), OrderPlaced(total_amount), tags=["priority"])
    result.raise_if_failed()


@reducer(PriorityOrderTotals)
class PriorityOrderTotalsReducer:
    def placed(
        self, event: OrderPlaced, current: PriorityOrderTotals | None, context: EventContext
    ) -> PriorityOrderTotals | None:
        # Python receives nonmatching events too; leave the state unchanged for those events.
        if "priority" not in context.tags:
            return current
        totals = current if current is not None else PriorityOrderTotals()
        return PriorityOrderTotals(totals.count + 1, totals.total + event.total_amount)
```
