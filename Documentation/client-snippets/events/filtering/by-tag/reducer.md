```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reducer


@event_type
@dataclass
class FilterByTagOrderPlaced:
    total_amount: Decimal


@dataclass
class PriorityOrderTotals:
    total_amount: Decimal


@reducer(PriorityOrderTotals)
class PriorityOrderTotalsReducer:
    def placed(
        self, event: FilterByTagOrderPlaced, current: PriorityOrderTotals | None, context: EventContext
    ) -> PriorityOrderTotals | None:
        # Python checks tags in the handler, not at delivery.
        if "priority" not in context.tags:
            return current
        return PriorityOrderTotals((current.total_amount if current else Decimal(0)) + event.total_amount)


async def place_priority_order(log: EventSequence, order_id: str, total_amount: Decimal) -> AppendResult:
    return await log.append(order_id, FilterByTagOrderPlaced(total_amount), tags=["priority"])
```
