```python
from dataclasses import dataclass

from cratis_chronicle import (
    AppendResult,
    ConcurrencyDimensions,
    EventSequence,
    EventStreamDefinition,
    event_source,
    event_type,
)


@event_type
@dataclass
class NoteAdded:
    text: str


@event_source(
    name="Project",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition(
            "Notes",
            "Notes on a project, one stream per author",
            ConcurrencyDimensions.EVENT_SOURCE_ID
            | ConcurrencyDimensions.EVENT_STREAM_TYPE
            | ConcurrencyDimensions.EVENT_STREAM_ID,
        ),
    ),
)
class ProjectEventSource:
    pass


async def add_note(log: EventSequence, project_id: str, author_id: str, text: str) -> AppendResult:
    # Different authors write to different streams of the same project.
    return await log.append(
        project_id,
        NoteAdded(text),
        event_source=ProjectEventSource,
        event_stream="Notes",
        event_stream_id=author_id,
    )
```
