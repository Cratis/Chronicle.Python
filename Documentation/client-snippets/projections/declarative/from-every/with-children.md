```python
from dataclasses import dataclass, field
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class OrderCreatedDeclarativeEveryChildren:
    order_number: str


@event_type
@dataclass
class ItemAddedDeclarativeEveryChildren:
    order_id: str
    product_id: str
    product_name: str
    quantity: int


@event_type
@dataclass
class ItemQuantityChangedDeclarativeEveryChildren:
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
        builder.from_(OrderCreatedDeclarativeEveryChildren).set("last_modified", from_context="occurred")

        # Python explicitly maps each item event to its parent as well as to the item.
        builder.from_(ItemAddedDeclarativeEveryChildren, key="order_id").set("last_modified", from_context="occurred")
        builder.from_(ItemQuantityChangedDeclarativeEveryChildren, key="order_id").set(
            "last_modified", from_context="occurred"
        )

        items = builder.children("items", identified_by="product_id")
        items.from_(ItemAddedDeclarativeEveryChildren, key="product_id", parent_key="order_id")
        items.from_(ItemQuantityChangedDeclarativeEveryChildren, key="product_id", parent_key="order_id")
```
