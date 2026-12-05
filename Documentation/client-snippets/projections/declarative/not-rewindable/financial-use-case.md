```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecNotRewindablePaymentProcessed:
    payment_id: str
    amount: float


@dataclass
class DecNotRewindableLedgerEntry:
    recorded_at: datetime | None = None
    transaction_type: str = ""


@projection(DecNotRewindableLedgerEntry)
class DecNotRewindableTransactionLedgerProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.not_rewindable()
        (
            builder.from_(DecNotRewindablePaymentProcessed)
            .set("recorded_at", from_context="occurred")
            .set_value("transaction_type", "PAYMENT")
        )
```
