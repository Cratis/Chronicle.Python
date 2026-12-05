```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, reducer


@event_type
@dataclass
class MetricRecorded:
    value: Decimal


@dataclass
class Statistics:
    sum: Decimal
    count: int
    average: Decimal


@reducer(Statistics)
class StatisticsReducer:
    def recorded(self, event: MetricRecorded, current: Statistics | None) -> Statistics:
        total = (current.sum if current else Decimal(0)) + event.value
        count = (current.count if current else 0) + 1
        return Statistics(total, count, total / count)
```
