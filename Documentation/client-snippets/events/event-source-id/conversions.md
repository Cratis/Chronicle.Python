```python
import uuid

from cratis_chronicle import EventStore


# Event source ids are strings. The client also accepts a UUID and appends its string form.
async def from_uuid(store: EventStore) -> None:
    # From a UUID — common for aggregate-style identifiers
    await store.event_log.append(uuid.uuid4(), OrderPlaced(customer_id, total))


async def from_string(store: EventStore) -> None:
    # From a string — useful for natural keys
    await store.event_log.append("order-42", OrderPlaced(customer_id, total))


def generated() -> str:
    # Generate a new random identifier
    return str(uuid.uuid4())
```
