```python
from dataclasses import dataclass, replace
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class ItemAdded:
    price: Decimal


@dataclass
class OrderSummary:
    total: Decimal


@reducer(OrderSummary)
class SkipOrderSummaryReducer:
    def item_added(
        self,
        event: ItemAdded,
        current: OrderSummary | None,
        context: EventContext,
    ) -> OrderSummary | None:
        # Can't add items if order doesn't exist
        if current is None:
            return None
        return replace(current, total=current.total + event.price)
```
