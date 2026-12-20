```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type, from_event


@event_type
@dataclass
class SupplierOnboarded:
    name: str


@from_event(SupplierOnboarded)
@dataclass
class Supplier:
    name: str = ""


async def register_supplier(store: EventStore) -> None:
    await store.event_types.register(SupplierOnboarded)
    await store.projections.register(Supplier)
```
