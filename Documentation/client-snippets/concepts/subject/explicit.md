```python
from dataclasses import dataclass

from cratis_chronicle import AppendResult, EventStore, event_type


@event_type
@dataclass
class SubjectShippingAddressChanged:
    street: str


async def change_address(store: EventStore, order_id: str, customer_id: str, street: str) -> AppendResult:
    return await store.event_log.append(order_id, SubjectShippingAddressChanged(street), subject=customer_id)
```
