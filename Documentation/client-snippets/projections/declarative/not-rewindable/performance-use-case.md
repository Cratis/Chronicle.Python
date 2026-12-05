```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecNotRewindableApiRequestCompleted:
    endpoint: str
    status_code: int
    duration_milliseconds: int


@dataclass
class DecNotRewindablePerformanceMetric:
    timestamp: datetime | None = None


@projection(DecNotRewindablePerformanceMetric)
class DecNotRewindablePerformanceMetricProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.not_rewindable()
        builder.from_(DecNotRewindableApiRequestCompleted).set("timestamp", from_context="occurred")
```
