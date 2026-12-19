```python
from dataclasses import dataclass
from uuid import UUID

from cratis_chronicle import EventStore


@dataclass
class CustomerListItem:
    id: UUID
    name: str


async def get_every_instance(store: EventStore) -> list[CustomerListItem]:
    return await store.read_models.get_all_instances(CustomerListItem)


async def get_first_page(store: EventStore) -> list[CustomerListItem]:
    return await store.read_models.get_instances(CustomerListItem, skip=0, take=20)
```
