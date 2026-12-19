```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbConstantKeyOrderPlaced:
    customer_name: str
    placed_at: datetime


@dataclass
class MbConstantKeyGlobalOrderSummary:
    last_customer: str = ""
    last_order_date: datetime | None = None


# Python uses a fluent key expression instead of a model-bound constant key.
@projection(MbConstantKeyGlobalOrderSummary)
class MbConstantKeyGlobalOrderSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(MbConstantKeyOrderPlaced, key="$value(global)")
            .set("last_customer", from_="customer_name")
            .set("last_order_date", from_="placed_at")
        )
```
