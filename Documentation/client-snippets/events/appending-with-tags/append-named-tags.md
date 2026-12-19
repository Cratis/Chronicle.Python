```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventSequence, NamedTag, event_type


@event_type
@dataclass
class NamedTaggedOrderPlaced:
    total: Decimal


async def place_order(log: EventSequence, order_id: str, checkout_session_id: str, total: Decimal) -> AppendResult:
    return await log.append(
        order_id,
        NamedTaggedOrderPlaced(total),
        named_tags=[NamedTag("checkout-session", checkout_session_id), NamedTag("sales-channel", "web")],
        tags=["checkout"],
    )
```
