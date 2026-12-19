```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection, tag


@event_type
@dataclass
class TaggingOrderPlaced:
    order_id: str


@event_type
@dataclass
class TaggingItemAddedToOrder:
    amount: Decimal


@dataclass
class TaggingOrderAnalytics:
    order_id: str = ""
    total_amount: Decimal = Decimal("0")


@tag("Analytics")
@projection(TaggingOrderAnalytics)
class TaggingOrderAnalyticsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TaggingOrderPlaced)
        builder.from_(TaggingItemAddedToOrder).add("total_amount", from_="amount")
```
