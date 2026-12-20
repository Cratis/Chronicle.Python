```python
from dataclasses import dataclass, field
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class PurchaseOrderCreated:
    order_number: str


@event_type
@dataclass
class LineItemAddedToOrder:
    order_id: str
    product_id: str
    product_name: str
    quantity: int


@event_type
@dataclass
class OrderItemQuantityChanged:
    order_id: str
    product_id: str
    quantity: int


@dataclass
class OrderItemDeclarativeEveryChildren:
    product_id: str = ""
    product_name: str = ""
    quantity: int = 0


@dataclass
class OrderDeclarativeEveryChildren:
    order_number: str = ""
    last_modified: datetime | None = None
    items: list[OrderItemDeclarativeEveryChildren] = field(default_factory=list)


@projection(OrderDeclarativeEveryChildren)
class OrderDeclarativeEveryChildrenProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(PurchaseOrderCreated).set("last_modified", from_context="occurred")

        # Python explicitly maps each item event to its parent as well as to the item.
        builder.from_(LineItemAddedToOrder, key="order_id").set("last_modified", from_context="occurred")
        builder.from_(OrderItemQuantityChanged, key="order_id").set("last_modified", from_context="occurred")

        items = builder.children("items", identified_by="product_id")
        items.from_(LineItemAddedToOrder, key="product_id", parent_key="order_id")
        items.from_(OrderItemQuantityChanged, key="product_id", parent_key="order_id")
```
