```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class CustomerAction:
    type: str
    description: str


@dataclass
class Activity:
    type: str
    timestamp: datetime | None
    description: str


@dataclass
class CustomerActivityLog:
    activities: list[Activity]


@reducer(CustomerActivityLog)
class CustomerActivityLogReducer:
    def recorded(
        self,
        event: CustomerAction,
        current: CustomerActivityLog | None,
        context: EventContext,
    ) -> CustomerActivityLog:
        # Copy rather than mutate: current.activities may still be referenced elsewhere
        activities = [*(current.activities if current else [])]
        activities.append(Activity(event.type, context.occurred, event.description))
        return CustomerActivityLog(activities)
```
