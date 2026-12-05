```python
from decimal import Decimal

from cratis_chronicle import EventStore, Identity, identity
from cratis_chronicle.correlation import current_identity


async def place_order_as(
    store: EventStore, subject: str, name: str, user_name: str, order_id: str, customer_id: str, total: Decimal
) -> None:
    # Events appended inside the block record this identity as their caused-by.
    with identity(Identity(subject=subject, name=name, user_name=user_name)):
        await store.event_log.append(order_id, OrderPlaced(customer_id, total))


def get_current() -> Identity:
    return current_identity()
```
