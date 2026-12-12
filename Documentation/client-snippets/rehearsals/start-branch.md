```python
from datetime import timedelta

from cratis_chronicle import Branch, BranchLease, BranchStatus, EventStore


async def start(store: EventStore, simulation_id: str) -> Branch:
    lease = BranchLease(duration=timedelta(days=2), grace_period=timedelta(days=7))
    return await store.branches.start("Simulation", simulation_id, lease, tags=["what-if"])


async def keep_alive(store: EventStore, simulation_id: str) -> None:
    branch = await store.branches.get("Simulation", simulation_id)
    if branch is not None and branch.status in (BranchStatus.ACTIVE, BranchStatus.EXPIRING, BranchStatus.EXPIRED):
        await branch.renew()
```
