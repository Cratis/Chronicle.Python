```python
from collections.abc import Iterable

from cratis_chronicle import EventStore


async def accept_simulation(store: EventStore, simulation_id: str, accepted: Iterable[int]) -> None:
    branch = await store.branches.get("Simulation", simulation_id)
    if branch is not None:
        await branch.merge(accepted)


async def promote_staging(store: EventStore) -> None:
    await store.branches.merge_rehearsal("Staging")
```
