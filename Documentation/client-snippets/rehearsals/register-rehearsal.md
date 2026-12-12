```python
from cratis_chronicle import EventStore


async def register(store: EventStore) -> None:
    await store.branches.register_rehearsal("Staging", allow_merge=False)
```
