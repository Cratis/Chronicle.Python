```python
from collections.abc import Awaitable, Callable

from cratis_chronicle import EventStore


# Infer additions from snapshots; accounts in the first snapshot count as first seen.
async def notify_on_first_seen(store: EventStore, added: Callable[[Account], Awaitable[None]]) -> None:
    previous_ids: set[str] = set()
    async with store.read_models.observe(Account) as snapshots:
        async for accounts in snapshots:
            current_ids = {account.id for account in accounts}
            for account in accounts:
                if account.id not in previous_ids:
                    await added(account)
            previous_ids = current_ids
```
