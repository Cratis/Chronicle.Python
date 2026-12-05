```python
from cratis_chronicle import AppendedEvent, EventStore


async def read_from(store: EventStore, sequence_number: int) -> list[AppendedEvent]:
    # Replays from a known checkpoint to rebuild projections or read models.
    return await store.event_log.get_from(sequence_number)
```
