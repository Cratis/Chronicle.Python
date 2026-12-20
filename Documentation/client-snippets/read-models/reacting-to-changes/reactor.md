```python
from collections.abc import Awaitable, Callable

from cratis_chronicle import EventStore, ReadModelChangeType


# Run this watcher with a registered Account model; Python dispatches changes explicitly.
async def notify_on_changes(
    store: EventStore,
    send_welcome: Callable[[str], Awaitable[None]],
    send_updated: Callable[[str], Awaitable[None]],
    send_closed: Callable[[str], Awaitable[None]],
) -> None:
    async with store.read_models.watch(Account) as changes:
        async for change in changes:
            if change.change_type == ReadModelChangeType.ADDED:
                await send_welcome(change.model_key)
            elif change.change_type == ReadModelChangeType.MODIFIED:
                await send_updated(change.model_key)
            elif change.change_type == ReadModelChangeType.REMOVED:
                await send_closed(change.model_key)
```
