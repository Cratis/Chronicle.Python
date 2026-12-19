```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventStore


@dataclass
class Order:
    customer_name: str
    total: Decimal


async def get_orders(store: EventStore) -> list[Order]:
    # Once a projection or reducer maintains Order, read its materialized page directly.
    return await store.read_models.get_instances(Order)
```
