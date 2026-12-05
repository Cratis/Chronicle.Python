```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyPaymentProcessed:
    amount: Decimal


@event_type
@dataclass
class ConcurrencyPaymentFailed:
    amount: Decimal


@event_type
@dataclass
class ConcurrencyPaymentRefunded:
    amount: Decimal


async def process_payment(store: EventStore, account_id: str, amount: Decimal) -> None:
    # Only check concurrency for payment-related events
    concurrency_scope = ConcurrencyScope(
        sequence_number=20,
        event_types=(ConcurrencyPaymentProcessed, ConcurrencyPaymentFailed, ConcurrencyPaymentRefunded),
    )

    await store.event_log.append(
        account_id,
        ConcurrencyPaymentProcessed(amount),
        concurrency_scope=concurrency_scope,
    )
```
