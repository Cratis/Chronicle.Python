```python
import uuid
from dataclasses import dataclass, replace
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class OrderCreated:
    order_id: uuid.UUID


@event_type
@dataclass
class ItemAddedToOrder:
    price: Decimal
    quantity: int


@event_type
@dataclass
class ItemRemovedFromOrder:
    price: Decimal
    quantity: int


@reducer(OrderSummary)
class OrderSummaryReducer:
    def created(self, event: OrderCreated, current: OrderSummary | None, context: EventContext) -> OrderSummary:
        return OrderSummary(
            order_id=event.order_id, total_amount=Decimal(0), item_count=0, last_updated=context.occurred
        )

    def item_added(
        self, event: ItemAddedToOrder, current: OrderSummary | None, context: EventContext
    ) -> OrderSummary | None:
        if current is None:
            return None  # Skip if order not created yet
        return replace(
            current,
            total_amount=current.total_amount + event.price * event.quantity,
            item_count=current.item_count + event.quantity,
            last_updated=context.occurred,
        )

    def item_removed(
        self, event: ItemRemovedFromOrder, current: OrderSummary | None, context: EventContext
    ) -> OrderSummary | None:
        if current is None:
            return None  # Skip if order not created yet
        return replace(
            current,
            total_amount=current.total_amount - event.price * event.quantity,
            item_count=current.item_count - event.quantity,
            last_updated=context.occurred,
        )
```
