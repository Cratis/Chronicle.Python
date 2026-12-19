```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, decrement, event_type, increment, model_bound, set_from


@event_type
@dataclass
class MbChildrenCountersItemAddedToCart:
    item_id: str
    product_name: str
    price: Decimal
    initial_quantity: int


@event_type
@dataclass
class MbChildrenCountersQuantityIncreased:
    item_id: str


@event_type
@dataclass
class MbChildrenCountersQuantityDecreased:
    item_id: str


# Child type with its own field markers
@dataclass
class MbChildrenCountersCartItem:
    id: str = ""
    product_name: Annotated[str, set_from(MbChildrenCountersItemAddedToCart, "product_name")] = ""
    price: Annotated[Decimal, set_from(MbChildrenCountersItemAddedToCart, "price")] = Decimal(0)
    quantity: Annotated[
        int,
        set_from(MbChildrenCountersItemAddedToCart, "initial_quantity"),
        increment(MbChildrenCountersQuantityIncreased),
        decrement(MbChildrenCountersQuantityDecreased),
    ] = 0


@model_bound
@dataclass
class MbChildrenCountersShoppingCart:
    cart_id: str = ""
    items: Annotated[
        list[MbChildrenCountersCartItem],
        children_from(MbChildrenCountersItemAddedToCart, key="item_id", identified_by="id"),
        children_from(MbChildrenCountersQuantityIncreased, key="item_id", identified_by="id"),
        children_from(MbChildrenCountersQuantityDecreased, key="item_id", identified_by="id"),
    ] = field(default_factory=list)
```
