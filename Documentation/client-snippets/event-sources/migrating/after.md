```python
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, EventStreamDefinition, event_source, reactor
from cratis_chronicle.event_sources import event_source_definition_of


PAYMENTS = EventStreamDefinition("payments")


@event_source(name="order", streams=(PAYMENTS,))
class OrderEventSource:
    pass


ORDER = event_source_definition_of(OrderEventSource)


async def receive_payment(log: EventSequence, order_id: str, amount: Decimal, period: str) -> AppendResult:
    return await log.append(
        order_id,
        PaymentReceived(amount),
        event_source=OrderEventSource,
        event_stream=PAYMENTS.name,
        event_stream_id=period,
    )


@reactor
class PaymentReactor:
    async def received(self, event: PaymentReceived, context: EventContext) -> None:
        # Check the same stored route in the handler so older and newer events both match.
        if (context.event_source_type, context.event_stream_type) != (ORDER.name, PAYMENTS.name):
            return
        print("Order payment received")
```
