```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, join, model_bound, set_from


@event_type
@dataclass
class MbJoinsLineItemAdded:
    product_id: str
    quantity: int


@event_type
@dataclass
class MbJoinsProductUpdated:
    product_name: str
    current_price: Decimal


# The line's key is the product id, so the joins to MbJoinsProductUpdated (raised on that
# same product's event source) go through the child's own key.
@dataclass
class MbJoinsOrderLine:
    product_id: str = ""
    quantity: Annotated[int, set_from(MbJoinsLineItemAdded)] = 0
    product_name: Annotated[str, join(MbJoinsProductUpdated, on="product_id", property="product_name")] = ""
    price: Annotated[Decimal, join(MbJoinsProductUpdated, on="product_id", property="current_price")] = Decimal(0)


@model_bound
@dataclass
class MbJoinsOrder:
    order_id: str = ""
    lines: Annotated[
        list[MbJoinsOrderLine],
        children_from(MbJoinsLineItemAdded, key="product_id"),
    ] = field(default_factory=list)
```
