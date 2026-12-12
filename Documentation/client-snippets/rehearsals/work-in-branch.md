```python
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from cratis_chronicle import Branch, BranchLease, EventStore, event_type


@event_type
@dataclass
class PriceChanged:
    price: Decimal


async def simulate(store: EventStore, simulation_id: str, product_id: str, price: Decimal) -> Branch:
    lease = BranchLease(duration=timedelta(hours=4), grace_period=timedelta(days=1))
    branch = await store.event_log.branch("Simulation", simulation_id, lease, tags=["pricing"])

    simulation = await branch.get_event_store()
    await simulation.event_log.append(product_id, PriceChanged(price))
    return branch
```
