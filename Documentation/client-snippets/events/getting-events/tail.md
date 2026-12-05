```python
from cratis_chronicle import AppendedEvent, EventSequenceNumber, EventStore


async def read_last(store: EventStore, count: int) -> list[AppendedEvent]:
    # Reads from the computed start and trims in memory to the requested count.
    tail = await store.event_log.get_tail_sequence_number()
    start = (
        tail - (count - 1)
        if tail != EventSequenceNumber.UNAVAILABLE and tail >= count
        else EventSequenceNumber.FIRST
    )
    events = await store.event_log.get_from(start)
    return events[-count:]
```
