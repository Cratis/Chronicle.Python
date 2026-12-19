```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CompositeOrderCreatedForItems:
    customer_id: str
    order_number: str


@event_type
@dataclass
class CompositeItemAddedToOrder:
    customer_id: str
    order_number: str
    product_id: str
    variant: str
    quantity: int


@dataclass
class CompositeItemKey:
    product_id: str
    variant: str


@dataclass
class CompositeOrderItem:
    id: CompositeItemKey
    product_id: str = ""
    variant: str = ""
    quantity: int = 0


@dataclass
class CompositeOrderWithItems:
    id: CompositeOrderKey
    order_items: list[CompositeOrderItem] = field(default_factory=list)


@projection(CompositeOrderWithItems)
class CompositeOrderItemsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        order_key = "$composite(customerId=customerId,orderNumber=orderNumber)"
        item_key = "$composite(productId=productId,variant=variant)"
        builder.from_(CompositeOrderCreatedForItems, key=order_key)
        items = builder.children("order_items", identified_by="id")
        items.from_(CompositeItemAddedToOrder, key=item_key, parent_key=order_key)
```
