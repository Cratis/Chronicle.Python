```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reactor


@event_type
@dataclass
class FilterByStreamTypePaymentCaptured:
    amount: Decimal


async def capture_payment(log: EventSequence, order_id: str, amount: Decimal) -> AppendResult:
    return await log.append(order_id, FilterByStreamTypePaymentCaptured(amount), event_stream_type="payments")


@reactor
class PaymentNotificationsReactor:
    async def captured(self, event: FilterByStreamTypePaymentCaptured, context: EventContext) -> None:
        # Python checks the stream type in the handler, not at delivery.
        if context.event_stream_type != "payments":
            return
        print("Payment captured in the payments stream")
```
