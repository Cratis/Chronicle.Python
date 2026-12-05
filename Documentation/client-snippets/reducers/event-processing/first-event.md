```python
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class DataRecorded:
    value: Decimal


@dataclass
class Analytics:
    event_count: int
    first_event_time: datetime | None
    last_event_time: datetime | None
    total_value: Decimal


@reducer(Analytics)
class AnalyticsReducer:
    def recorded(self, event: DataRecorded, current: Analytics | None, context: EventContext) -> Analytics:
        if current is None:
            # First event - initialize state
            return Analytics(
                event_count=1,
                first_event_time=context.occurred,
                last_event_time=context.occurred,
                total_value=event.value,
            )

        # Update existing state
        return replace(
            current,
            event_count=current.event_count + 1,
            last_event_time=context.occurred,
            total_value=current.total_value + event.value,
        )
```
