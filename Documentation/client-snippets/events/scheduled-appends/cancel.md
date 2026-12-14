```python
from cratis_chronicle import EventStore


async def cancel_trial(store: EventStore, vessel_id: str) -> bool:
    result = await store.event_log.cancel_scheduled_append(f"trial:{vessel_id}")

    # Cancelled now or earlier: the event is guaranteed never to be appended by this schedule.
    # Delivered or delivering: it is too late.
    return result.is_cancelled
```
