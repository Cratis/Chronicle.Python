```python
import uuid
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import concept, event_type


@concept
@dataclass(frozen=True)
class ModelingEventsOrderId:
    value: uuid.UUID


@dataclass
class ModelingEventsMoney:
    amount: Decimal
    currency: str


# Nullable smell — "sometimes there's a discount, sometimes not"
@event_type
@dataclass
class ModelingEventsOrderPlacedWithNullableDiscount:
    id: ModelingEventsOrderId
    total: ModelingEventsMoney
    discount: ModelingEventsMoney | None


# Two facts
@event_type
@dataclass
class ModelingEventsOrderPlaced:
    id: ModelingEventsOrderId
    total: ModelingEventsMoney


@event_type
@dataclass
class ModelingEventsDiscountApplied:
    id: ModelingEventsOrderId
    amount: ModelingEventsMoney
```
