```python
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class OrderCreated:
    order_id: uuid.UUID


@event_type
@dataclass
class ItemAdded:
    price: Decimal


@dataclass
class OrderSummary:
    order_id: uuid.UUID
    total: Decimal
    last_updated: datetime | None


# Methods are matched by the event type annotated on their first parameter; the name is free.
# The current read model and an optional EventContext are recognized by their annotations.
@reducer(OrderSummary)
class OrderSummaryReducer:
    def created(self, event: OrderCreated, current: OrderSummary | None, context: EventContext) -> OrderSummary:
        return OrderSummary(event.order_id, Decimal(0), context.occurred)

    def item_added(self, event: ItemAdded, current: OrderSummary | None, context: EventContext) -> OrderSummary | None:
        if current is None:
            return None  # Skip if no order exists
        return replace(current, total=current.total + event.price, last_updated=context.occurred)
```
