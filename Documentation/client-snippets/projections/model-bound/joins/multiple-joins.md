```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, join, model_bound, set_from


@event_type
@dataclass
class MbJoinsMultipleOrderPlaced:
    customer_id: str


@event_type
@dataclass
class MbJoinsMultipleCustomerCreated:
    name: str


@event_type
@dataclass
class MbJoinsCustomerUpdated:
    email: str


@event_type
@dataclass
class MbJoinsShippingAddressSet:
    address: str


@model_bound
@dataclass
class MbJoinsEnrichedOrder:
    order_id: str = ""
    customer_id: Annotated[str, set_from(MbJoinsMultipleOrderPlaced)] = ""
    customer_name: Annotated[str, join(MbJoinsMultipleCustomerCreated, on="customer_id", property="name")] = ""
    customer_email: Annotated[str, join(MbJoinsCustomerUpdated, on="customer_id", property="email")] = ""
    # MbJoinsShippingAddressSet is raised on the order's own event source, so it joins on the
    # read model's own key rather than a separate correlating property.
    shipping_address: Annotated[str, join(MbJoinsShippingAddressSet, on="order_id", property="address")] = ""
```
