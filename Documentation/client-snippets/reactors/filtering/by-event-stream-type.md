```python
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class PaymentCaptured:
    amount: Decimal


async def capture_payment(store: EventStore, amount: Decimal) -> None:
    result = await store.event_log.append(uuid4(), PaymentCaptured(amount), event_stream_type="payments")
    result.raise_if_failed()


@reactor
class PaymentReceivedNotifier:
    def captured(self, event: PaymentCaptured, context: EventContext) -> None:
        # Python receives all PaymentCaptured events; this check limits the work, not delivery.
        if context.event_stream_type == "payments":
            self._notify(context.event_source_id, event.amount)

    def _notify(self, payment_id: str, amount: Decimal) -> None: ...
```
