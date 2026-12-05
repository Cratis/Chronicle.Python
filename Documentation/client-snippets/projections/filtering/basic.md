```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class FilteringOrderPlaced:
    customer_id: str
    total_amount: Decimal


@event_type
@dataclass
class FilteringOrderShipped:
    shipped_at: datetime


@dataclass
class FilteringOrderSummary:
    customer_id: str = ""
    total_amount: Decimal = Decimal(0)
    shipped_at: datetime | None = None


@projection(FilteringOrderSummary)
class FilteringOrderSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # The declared event types are the projection's whole input.
        builder.from_(FilteringOrderPlaced)
        builder.from_(FilteringOrderShipped)
```
