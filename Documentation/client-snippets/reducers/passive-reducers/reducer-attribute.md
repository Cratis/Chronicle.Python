```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class DataRecorded:
    value: Decimal


@dataclass
class Analytics:
    record_count: int
    total_value: Decimal
    last_updated: datetime | None


@reducer(Analytics, active=False)
class TemporaryAnalyticsReducer:
    def recorded(self, event: DataRecorded, current: Analytics | None, context: EventContext) -> Analytics:
        count = current.record_count if current else 0
        total = current.total_value if current else Decimal(0)
        return Analytics(count + 1, total + event.value, context.occurred)
```
