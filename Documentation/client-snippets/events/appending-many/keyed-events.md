```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendManyResult, EventSequence, event_type


@event_type
@dataclass
class PaymentCaptured:
    amount: Decimal


@event_type
@dataclass
class ReceiptRequested:
    pass


async def record_payment(log: EventSequence, order_id: str, payment_id: str, amount: Decimal) -> AppendManyResult:
    # In Python, every event in a keyed batch needs a key and shares one event source ID.
    return await log.append_many_once(
        order_id,
        [
            (PaymentCaptured(amount), f"payment:{payment_id}:captured"),
            (ReceiptRequested(), f"payment:{payment_id}:receipt-requested"),
        ],
    )
```
