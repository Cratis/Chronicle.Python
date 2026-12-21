```python
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import children_from, event_type, join, model_bound, set_from

# Events


@event_type
@dataclass
class MbJoinsFullOrderPlaced:
    customer_id: str
    placed_at: datetime


@event_type
@dataclass
class MbJoinsFullCustomerRegistered:
    name: str
    email: str


@event_type
@dataclass
class MbJoinsFullCustomerProfileUpdated:
    phone_number: str


@event_type
@dataclass
class MbJoinsFullLineItemAdded:
    product_id: str
    quantity: int


@event_type
@dataclass
class MbJoinsFullProductCreated:
    name: str
    price: Decimal


@event_type
@dataclass
class MbJoinsFullProductPriceChanged:
    new_price: Decimal


# Read models


# Keyed by product id, so the joins below go through the child's own key.
@dataclass
class MbJoinsFullLineItemDetails:
    product_id: str = ""
    quantity: Annotated[int, set_from(MbJoinsFullLineItemAdded)] = 0
    # Join product information
    product_name: Annotated[str, join(MbJoinsFullProductCreated, on="product_id", property="name")] = ""
    price: Annotated[
        Decimal,
        join(MbJoinsFullProductCreated, on="product_id", property="price"),
        join(MbJoinsFullProductPriceChanged, on="product_id", property="new_price"),
    ] = Decimal(0)


@model_bound
@dataclass
class MbJoinsFullOrderDetails:
    order_id: str = ""
    placed_at: Annotated[datetime | None, set_from(MbJoinsFullOrderPlaced)] = None
    customer_id: Annotated[str, set_from(MbJoinsFullOrderPlaced)] = ""
    # Join customer information
    customer_name: Annotated[str, join(MbJoinsFullCustomerRegistered, on="customer_id", property="name")] = ""
    customer_email: Annotated[str, join(MbJoinsFullCustomerRegistered, on="customer_id", property="email")] = ""
    customer_phone: Annotated[
        str, join(MbJoinsFullCustomerProfileUpdated, on="customer_id", property="phone_number")
    ] = ""
    items: Annotated[
        list[MbJoinsFullLineItemDetails],
        children_from(MbJoinsFullLineItemAdded, key="product_id"),
    ] = field(default_factory=list)
```
