```python
import uuid
from decimal import Decimal

from cratis_chronicle import EventStore, correlation
from cratis_chronicle.correlation import current_correlation_id


def get_current() -> uuid.UUID:
    return current_correlation_id()


async def handle_request(store: EventStore, order_id: str, customer_id: str, total: Decimal) -> None:
    # A new correlation id for this request; pass one in to continue an existing correlation.
    with correlation() as correlation_id:
        print(f"Handling request {correlation_id}")
        await store.event_log.append(order_id, OrderPlaced(customer_id, total))
```
