```python
import uuid
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EVENT_LOG, EventContext, event_type, reducer


@event_type
@dataclass
class OrderPlaced:
    order_id: uuid.UUID


@dataclass
class OrderSummary:
    order_count: int
    last_order_at: datetime | None


# EVENT_LOG is the default; naming it states the intent.
@reducer(OrderSummary, event_sequence=EVENT_LOG)
class LocalOrderSummaryReducer:
    def placed(
        self,
        event: OrderPlaced,
        current: OrderSummary | None,
        context: EventContext,
    ) -> OrderSummary:
        count = current.order_count if current else 0
        return OrderSummary(count + 1, context.occurred)
```
