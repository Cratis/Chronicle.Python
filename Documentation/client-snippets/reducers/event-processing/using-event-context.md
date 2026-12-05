```python
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class OrderPlaced:
    order_id: uuid.UUID
    amount: Decimal


@dataclass
class OrderSummaryWithContext:
    order_id: uuid.UUID
    total: Decimal
    placed_at: datetime | None
    placed_by: str
    correlation_id: uuid.UUID | None


@reducer(OrderSummaryWithContext)
class OrderSummaryWithContextReducer:
    def placed(
        self,
        event: OrderPlaced,
        current: OrderSummaryWithContext | None,
        context: EventContext,
    ) -> OrderSummaryWithContext:
        return OrderSummaryWithContext(
            order_id=event.order_id,
            total=event.amount,
            placed_at=context.occurred,
            placed_by=context.caused_by.name if context.caused_by else "",
            correlation_id=context.correlation_id,
        )
```
