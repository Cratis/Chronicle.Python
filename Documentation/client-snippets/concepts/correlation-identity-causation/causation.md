```python
from decimal import Decimal

from cratis_chronicle import EventStore, causation


async def place_order(store: EventStore, order_id: str, customer_id: str, total: Decimal) -> None:
    # Every event appended inside the block carries this link in its causation chain.
    with causation("MyApp.Commands.PlaceOrder", {"orderId": order_id}):
        await store.event_log.append(order_id, OrderPlaced(customer_id, total))
```
