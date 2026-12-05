```python
import uuid
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class OrderCreated:
    order_id: uuid.UUID


@event_type
@dataclass
class OrderPaid:
    order_id: uuid.UUID


@event_type
@dataclass
class OrderShipped:
    order_id: uuid.UUID


@event_type
@dataclass
class OrderDelivered:
    order_id: uuid.UUID


@event_type
@dataclass
class OrderCancelled:
    order_id: uuid.UUID


@dataclass
class OrderStatus:
    state: str
    last_updated: datetime | None


@reducer(OrderStatus)
class OrderStatusReducer:
    def created(self, event: OrderCreated, current: OrderStatus | None, context: EventContext) -> OrderStatus:
        return OrderStatus("Created", context.occurred)

    def paid(self, event: OrderPaid, current: OrderStatus | None, context: EventContext) -> OrderStatus:
        return OrderStatus("Paid", context.occurred)

    def shipped(self, event: OrderShipped, current: OrderStatus | None, context: EventContext) -> OrderStatus:
        return OrderStatus("Shipped", context.occurred)

    def delivered(self, event: OrderDelivered, current: OrderStatus | None, context: EventContext) -> OrderStatus:
        return OrderStatus("Delivered", context.occurred)

    def cancelled(self, event: OrderCancelled, current: OrderStatus | None, context: EventContext) -> OrderStatus:
        return OrderStatus("Cancelled", context.occurred)
```
