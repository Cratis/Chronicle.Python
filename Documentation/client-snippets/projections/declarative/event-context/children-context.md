```python
from dataclasses import dataclass, field
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecEventContextActivityPerformed:
    activity_id: str
    activity_type: str


@dataclass
class DecEventContextActivityLogEntry:
    activity_id: str = ""
    timestamp: datetime | None = None
    sequence_number: int = 0


@dataclass
class DecEventContextUserWithActivityLog:
    activity_log: list[DecEventContextActivityLogEntry] = field(default_factory=list)


@projection(DecEventContextUserWithActivityLog)
class DecEventContextUserActivityLogProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.children("activity_log", identified_by="activity_id")
            .from_(DecEventContextActivityPerformed, key="activity_id")
            .set("timestamp", from_context="occurred")
            .set("sequence_number", from_context="sequence_number")
        )
```
