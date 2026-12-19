```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound


@event_type
@dataclass
class MbChildrenLineItemAdded:
    item_id: str
    product_name: str
    quantity: int
    price: Decimal


@dataclass
class MbChildrenLineItem:
    id: str = ""  # identified_by names this property as the child's key
    product_name: str = ""
    quantity: int = 0
    price: Decimal = Decimal(0)


@model_bound
@dataclass
class MbChildrenOrder:
    order_id: str = ""
    items: Annotated[
        list[MbChildrenLineItem],
        children_from(MbChildrenLineItemAdded, key="item_id", identified_by="id"),
    ] = field(default_factory=list)
```
