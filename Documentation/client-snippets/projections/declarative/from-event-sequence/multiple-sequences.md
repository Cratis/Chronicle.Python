```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecFromEventSequencePackageCreated:
    package_id: str


@event_type
@dataclass
class DecFromEventSequencePackageShipped:
    package_id: str
    shipped_at: datetime


@event_type
@dataclass
class DecFromEventSequencePackageDelivered:
    package_id: str
    delivered_at: datetime


@dataclass
class DecFromEventSequenceShipping:
    package_id: str = ""
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None


# Projection for order management events
@projection(DecFromEventSequenceOrder, event_sequence="order-management")
class DecFromEventSequenceMultiOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFromEventSequenceOrderCreated).set_value(
            "status", DecFromEventSequenceOrderStatus.CREATED.value
        )


# Projection for shipping events from a different sequence
@projection(DecFromEventSequenceShipping, event_sequence="shipping-management")
class DecFromEventSequenceShippingProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFromEventSequencePackageCreated)
        builder.from_(DecFromEventSequencePackageShipped)
        builder.from_(DecFromEventSequencePackageDelivered)
```
