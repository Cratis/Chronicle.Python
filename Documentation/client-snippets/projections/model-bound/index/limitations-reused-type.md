```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ScopedAddressOrderPlaced:
    customer_name: str


@event_type
@dataclass
class ScopedAddressProductRegistered:
    name: str


@dataclass
class ScopedAddress:
    name: str = ""


@dataclass
class ScopedAddressOrder:
    billing_address: ScopedAddress | None = None
    shipping_address: ScopedAddress | None = None


# Python targets the two property paths directly instead of declaring nested scopes.
@projection(ScopedAddressOrder)
class ScopedAddressOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ScopedAddressOrderPlaced).set("billing_address.name", from_="customer_name")
        builder.from_(ScopedAddressProductRegistered).set("shipping_address.name", from_="name")
```
