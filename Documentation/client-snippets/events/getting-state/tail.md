```python
from cratis_chronicle import EventStore


async def capture_tail(store: EventStore) -> int:
    # Persists the current tail so processing can resume later.
    return await store.event_log.get_tail_sequence_number()
```
