```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, reducer, tag


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


@dataclass
class OrderAnalytics:
    order_count: int
    total_amount: Decimal


@tag("Analytics")
@reducer(OrderAnalytics)
class OrderAnalyticsReducer:
    def placed(self, event: OrderPlaced, current: OrderAnalytics | None) -> OrderAnalytics:
        count = current.order_count if current else 0
        total = current.total_amount if current else Decimal(0)
        return OrderAnalytics(count + 1, total + event.total_amount)
```
