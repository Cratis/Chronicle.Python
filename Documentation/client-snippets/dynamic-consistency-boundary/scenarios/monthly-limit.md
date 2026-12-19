```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import cast

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber, event_type


@event_type
@dataclass
class MoneyWithdrawn:
    amount: Decimal


async def withdraw(event_log: EventSequence, account_id: str, month: date, amount: Decimal) -> str:
    if amount <= 0:
        raise ValueError("The withdrawal amount must be positive.")

    source_type, stream_type, stream_id = "BankAccount", "Transactions", month.strftime("%Y-%m")
    event_types = (MoneyWithdrawn,)
    # Fold and guard the same stream explicitly; every withdrawal writer must use this route.
    tail = await event_log.get_tail_sequence_number(
        event_source_id=account_id,
        event_source_type=source_type,
        event_stream_type=stream_type,
        event_stream_id=stream_id,
        event_types=event_types,
    )
    history = await event_log.get_for_event_source_id(
        account_id,
        event_source_type=source_type,
        event_stream_type=stream_type,
        event_stream_id=stream_id,
        event_types=event_types,
    )
    total = sum((cast(MoneyWithdrawn, entry.content).amount for entry in history), Decimal(0))
    if total + amount > Decimal(5000):
        return "monthly_limit_reached"

    scope = ConcurrencyScope(
        tail,
        event_source_type=source_type,
        event_stream_type=stream_type,
        event_stream_id=stream_id,
        event_types=event_types,
        expects_no_matching_event=tail == EventSequenceNumber.UNAVAILABLE,
    )
    result = await event_log.append(
        account_id,
        MoneyWithdrawn(amount),
        event_source_type=source_type,
        event_stream_type=stream_type,
        event_stream_id=stream_id,
        concurrency_scope=scope,
    )
    if result.concurrency_violations:
        return "changed_concurrently"
    return "withdrawn" if result.is_success else "failed"


await store.event_types.register(MoneyWithdrawn)
```
