```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendOutcome, EventSequence, event_type


@event_type
@dataclass
class OrderPlacedOnce:
    customer_id: str
    total: Decimal


async def place_order(log: EventSequence, order_id: str, customer_id: str, total: Decimal) -> None:
    # Use a kernel that supports keyed appends. A retry must reuse the same key and payload.
    key = f"place-order:{order_id}"
    result = await log.append_once(order_id, OrderPlacedOnce(customer_id, total), key)

    if result.idempotency_conflicts:
        conflict = result.idempotency_conflicts[0]
        print(f"Append key already identifies event #{conflict.existing_sequence_number}: {conflict.reason.name}")
        return

    result.raise_if_failed()
    if result.outcome == AppendOutcome.COMMITTED:
        print("This call placed the order.")
    elif result.outcome in (AppendOutcome.ALREADY_APPENDED, AppendOutcome.ALREADY_APPENDED_AFTER_ERASURE):
        print("An earlier attempt already wrote the event; nothing was written now.")
```
