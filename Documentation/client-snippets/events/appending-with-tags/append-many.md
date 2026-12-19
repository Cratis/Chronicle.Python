```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendManyResult, EventSequence, event_type


@event_type
@dataclass
class TaggedCheckoutConfirmed:
    total: Decimal


@event_type
@dataclass
class TaggedReceiptRequested:
    pass


async def confirm_checkout(log: EventSequence, order_id: str, total: Decimal) -> AppendManyResult:
    # The Python batch writes both events to one event source ID.
    return await log.append_many(
        order_id,
        [TaggedCheckoutConfirmed(total), TaggedReceiptRequested()],
        tags=["checkout", "audit"],
    )
```
