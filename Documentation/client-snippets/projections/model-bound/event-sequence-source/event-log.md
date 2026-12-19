```python
from dataclasses import dataclass

from cratis_chronicle import EVENT_LOG, ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbEventSeqLocalEvent:
    data: str


@dataclass
class MbEventSeqLocalSnapshot:
    id: str = ""
    data: str = ""


# The event log is the default; pass it explicitly to name the source.
@projection(MbEventSeqLocalSnapshot, event_sequence=EVENT_LOG)
class MbEventSeqLocalProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbEventSeqLocalEvent).set_from_event_source_id("id").set("data")
```
