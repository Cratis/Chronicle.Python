```python
from collections.abc import Awaitable, Callable

from cratis_chronicle import EventStore, ReadModelChangeType


# Adapt each modification to the collection handler; this does not batch changes.
async def sync_on_modification(store: EventStore, sync: Callable[[list[Account]], Awaitable[None]]) -> None:
    async with store.read_models.watch(Account) as changes:
        async for change in changes:
            if change.change_type == ReadModelChangeType.MODIFIED and change.instance is not None:
                await sync([change.instance])
```
