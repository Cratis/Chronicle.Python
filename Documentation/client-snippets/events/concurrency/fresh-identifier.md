```python
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class OrderPlaced:
    customer_id: str


@event_type
@dataclass
class OrderLineAdded:
    sku: str
    quantity: int


@dataclass
class OrderLine:
    sku: str
    quantity: int


MAX_ATTEMPTS = 3


# new_order_id mints a generated identifier, for example a TypeID such as order_01h455vb4pex5vsknk084sn02q.
async def place_order(
    store: EventStore, customer_id: str, lines: Iterable[OrderLine], new_order_id: Callable[[], str]
) -> str | None:
    lines = list(lines)
    for _ in range(MAX_ATTEMPTS):
        order_id = new_order_id()

        # "No event may exist for this order id yet" - the proof that the generated identifier is new.
        must_be_new = ConcurrencyScope(expects_no_matching_event=True)

        events = [OrderPlaced(customer_id), *(OrderLineAdded(line.sku, line.quantity) for line in lines)]
        result = await store.event_log.append_many(order_id, events, concurrency_scope=must_be_new)
        if result.is_success:
            return order_id

        if not result.concurrency_violations:
            raise RuntimeError("The order could not be placed.")

        # The identifier was taken. Nothing was appended, so mint a new one and try again.
    return None
```
