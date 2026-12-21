```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendManyResult, EventSequence, NamedTag, event_type


@event_type
@dataclass
class NamedTaggedCheckoutConfirmed:
    total: Decimal


@event_type
@dataclass
class NamedTaggedReceiptRequested:
    pass


async def confirm_checkout(
    log: EventSequence, order_id: str, checkout_session_id: str, total: Decimal
) -> AppendManyResult:
    # For this single-source batch, Python accepts shared named tags, not per-entry tags.
    return await log.append_many(
        order_id,
        [NamedTaggedCheckoutConfirmed(total), NamedTaggedReceiptRequested()],
        named_tags=[NamedTag("checkout-session", checkout_session_id), NamedTag("sales-channel", "web")],
        tags=["checkout"],
    )
```
