```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecEventContextUserActionForKey:
    user_id: str
    action_type: str


@dataclass
class DecEventContextEventLogKey:
    date: datetime
    sequence_number: int


@dataclass
class DecEventContextEventLogEntry:
    id: DecEventContextEventLogKey
    action_type: str = ""
    user_id: str = ""


@projection(DecEventContextEventLogEntry)
class DecEventContextEventLogProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        log_key = "$composite(date=$eventContext(occurred),sequenceNumber=$eventContext(sequenceNumber))"
        builder.from_(DecEventContextUserActionForKey, key=log_key)
```
