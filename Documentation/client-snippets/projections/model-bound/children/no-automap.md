```python
from dataclasses import dataclass, field
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbChildrenNoAutoMapLineItemAdded:
    item_id: str
    product_name: str
    quantity: int
    price: Decimal


@dataclass
class MbChildrenNoAutoMapLineItem:
    id: str = ""
    product_name: str = ""
    quantity: int = 0
    price: Decimal = Decimal(0)


@dataclass
class MbChildrenNoAutoMapOrder:
    order_id: str = ""
    items: list[MbChildrenNoAutoMapLineItem] = field(default_factory=list)


@projection(MbChildrenNoAutoMapOrder)
class MbChildrenNoAutoMapOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        items = builder.children("items", identified_by="id")
        # Disable automapping on the fluent collection rather than the child type.
        items.no_auto_map()
        items.from_(MbChildrenNoAutoMapLineItemAdded, key="item_id").set("product_name").set("quantity").set("price")
```
