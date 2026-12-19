```python
from collections.abc import Awaitable, Callable

from cratis_chronicle import EventStore, ReadModelChangeType


# Pass dependencies explicitly; a projection-backed watch includes the causing event's sequence number.
async def audit_on_modification(
    store: EventStore,
    notify: Callable[[str], Awaitable[None]],
    record: Callable[[str, int], None],
) -> None:
    async with store.read_models.watch(Account) as changes:
        async for change in changes:
            if change.change_type == ReadModelChangeType.MODIFIED:
                record(change.model_key, change.event_sequence_number)
                await notify(change.model_key)
```
