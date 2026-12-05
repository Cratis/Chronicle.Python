```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class TaggingDynamicTagsEventOccurred:
    data: str


async def record_production_critical(store: EventStore, event_source_id: str) -> None:
    await store.event_log.append(
        event_source_id, TaggingDynamicTagsEventOccurred("production issue"), tags=["production", "critical"]
    )


async def record_development_test(store: EventStore, event_source_id: str) -> None:
    await store.event_log.append(
        event_source_id, TaggingDynamicTagsEventOccurred("test run"), tags=["development", "testing"]
    )


async def record_batch_migration(store: EventStore, event_source_id: str) -> None:
    await store.event_log.append(
        event_source_id, TaggingDynamicTagsEventOccurred("batch migration"), tags=["migration", "batch-process"]
    )
```
