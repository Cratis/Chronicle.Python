```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, removed_with, set_from


@event_type
@dataclass
class MbRemovalFullShoppingCartCreated:
    customer_name: str


@event_type
@dataclass
class MbRemovalFullItemAddedToCart:
    item_id: str
    product_name: str
    price: Decimal


@event_type
@dataclass
class MbRemovalFullItemRemovedFromCart:
    cart_id: str
    item_id: str


@event_type
@dataclass
class MbRemovalFullCartCheckedOut:
    pass


@event_type
@dataclass
class MbRemovalFullCartAbandoned:
    pass


@dataclass
class MbRemovalFullCartItem:
    id: str = ""
    product: Annotated[str, set_from(MbRemovalFullItemAddedToCart, "product_name")] = ""
    price: Decimal = Decimal(0)


@removed_with(MbRemovalFullCartCheckedOut)
@removed_with(MbRemovalFullCartAbandoned)
@dataclass
class MbRemovalFullShoppingCart:
    id: str = ""
    customer: Annotated[str, set_from(MbRemovalFullShoppingCartCreated, "customer_name")] = ""
    # Python declares item removal on the collection, not the item type.
    items: Annotated[
        list[MbRemovalFullCartItem],
        children_from(MbRemovalFullItemAddedToCart, key="item_id", identified_by="id"),
        removed_with(MbRemovalFullItemRemovedFromCart, key="item_id", parent_key="cart_id"),
    ] = field(default_factory=list)
```
