```python
from dataclasses import dataclass, field
from decimal import Decimal

from cratis_chronicle import event_type, from_event


@dataclass
class ConventionAddress:
    street: str = ""
    city: str = ""
    postal_code: str = ""


@dataclass
class ConventionLineItem:
    product_name: str = ""
    unit_price: Decimal = Decimal(0)
    quantity: int = 0


@event_type
@dataclass
class ConventionCustomerRegistered:
    first_name: str
    last_name: str
    billing_address: ConventionAddress
    shipping_address: ConventionAddress


@event_type
@dataclass
class ConventionOrderCreated:
    customer_email: str
    items: list[ConventionLineItem]
    tags: list[str]


@from_event(ConventionCustomerRegistered)
@dataclass
class ConventionCustomer:
    id: str = ""
    first_name: str = ""
    last_name: str = ""
    billing_address: ConventionAddress = field(default_factory=ConventionAddress)
    shipping_address: ConventionAddress = field(default_factory=ConventionAddress)


@from_event(ConventionOrderCreated)
@dataclass
class ConventionOrder:
    id: str = ""
    customer_email: str = ""
    items: list[ConventionLineItem] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
```
