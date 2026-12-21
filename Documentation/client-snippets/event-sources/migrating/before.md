```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reactor


@event_type
@dataclass
class PaymentReceived:
    amount: Decimal


async def receive_payment(log: EventSequence, order_id: str, amount: Decimal, period: str) -> AppendResult:
    return await log.append(
        order_id,
        PaymentReceived(amount),
        event_source_type="order",
        event_stream_type="payments",
        event_stream_id=period,
    )


@reactor
class PaymentReactor:
    async def received(self, event: PaymentReceived, context: EventContext) -> None:
        # Python checks routing in the handler, not at delivery.
        if (context.event_source_type, context.event_stream_type) != ("order", "payments"):
            return
        print("Order payment received")
```
