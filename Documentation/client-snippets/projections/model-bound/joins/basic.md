```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, join, model_bound, set_from


@event_type
@dataclass
class MbJoinsOrderPlaced:
    customer_id: str
    amount: Decimal


@event_type
@dataclass
class MbJoinsCustomerCreated:
    name: str


@model_bound
@dataclass
class MbJoinsOrderSummary:
    order_id: str = ""
    amount: Annotated[Decimal, set_from(MbJoinsOrderPlaced)] = Decimal(0)
    customer_id: Annotated[str, set_from(MbJoinsOrderPlaced)] = ""
    customer_name: Annotated[str, join(MbJoinsCustomerCreated, on="customer_id", property="name")] = ""
```
