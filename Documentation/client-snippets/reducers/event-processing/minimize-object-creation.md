```python
from dataclasses import dataclass, replace
from decimal import Decimal

from cratis_chronicle import event_type, reducer


@event_type
@dataclass
class MetricRecorded:
    value: Decimal


@dataclass
class Stats:
    count: int
    sum: Decimal


@reducer(Stats)
class MinimalStatsReducer:
    # Efficient - only creates a new object when needed
    def recorded(self, event: MetricRecorded, current: Stats | None) -> Stats:
        if current is None:
            return Stats(count=1, sum=event.value)
        return replace(current, count=current.count + 1, sum=current.sum + event.value)
```
