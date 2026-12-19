```python
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from cratis_chronicle import EventStore


@dataclass
class LiveOrder:
    order_id: str
    status: str


# The caller enters and exits the observation with async with.
def all_orders(store: EventStore) -> AbstractAsyncContextManager[AsyncIterator[list[LiveOrder]]]:
    return store.read_models.observe(LiveOrder)


def orders_by_status(
    store: EventStore, status: str
) -> AbstractAsyncContextManager[AsyncIterator[list[LiveOrder]]]:
    return store.read_models.observe(LiveOrder, filter=lambda order: order.status == status)
```
