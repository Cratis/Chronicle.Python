```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound


@event_type
@dataclass
class MbChildrenAutoMapLineItemAdded:
    item_id: str
    product_name: str
    quantity: int
    price: Decimal


@dataclass
class MbChildrenAutoMapLineItem:
    id: str = ""
    product_name: str = ""  # Automatically mapped from MbChildrenAutoMapLineItemAdded.product_name
    quantity: int = 0  # Automatically mapped from MbChildrenAutoMapLineItemAdded.quantity
    price: Decimal = Decimal(0)  # Automatically mapped from MbChildrenAutoMapLineItemAdded.price


@model_bound
@dataclass
class MbChildrenAutoMapOrder:
    order_id: str = ""
    items: Annotated[
        list[MbChildrenAutoMapLineItem],
        children_from(MbChildrenAutoMapLineItemAdded, key="item_id", identified_by="id"),
    ] = field(default_factory=list)
```
