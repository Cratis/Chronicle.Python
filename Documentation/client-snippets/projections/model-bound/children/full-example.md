```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound, removed_with, set_from


@event_type
@dataclass
class MbChildrenFullOrderCreated:
    customer_name: str


@event_type
@dataclass
class MbChildrenFullLineItemAdded:
    item_id: str
    product_name: str
    initial_quantity: int
    unit_price: Decimal


@event_type
@dataclass
class MbChildrenFullQuantityAdjusted:
    item_id: str
    new_quantity: int


@event_type
@dataclass
class MbChildrenFullLineItemRemoved:
    item_id: str


@dataclass
class MbChildrenFullOrderLine:
    id: str = ""
    product: Annotated[str, set_from(MbChildrenFullLineItemAdded, "product_name")] = ""
    quantity: Annotated[
        int,
        set_from(MbChildrenFullLineItemAdded, "initial_quantity"),
        set_from(MbChildrenFullQuantityAdjusted, "new_quantity"),
    ] = 0
    unit_price: Decimal = Decimal(0)


@model_bound
@dataclass
class MbChildrenFullOrder:
    id: str = ""
    customer: Annotated[str, set_from(MbChildrenFullOrderCreated, "customer_name")] = ""
    # Python declares both line updates on the parent collection.
    lines: Annotated[
        list[MbChildrenFullOrderLine],
        children_from(MbChildrenFullLineItemAdded, key="item_id", identified_by="id"),
        children_from(MbChildrenFullQuantityAdjusted, key="item_id", identified_by="id"),
        removed_with(MbChildrenFullLineItemRemoved, key="item_id"),
    ] = field(default_factory=list)
```
