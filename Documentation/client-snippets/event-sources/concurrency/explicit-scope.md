```python
from collections.abc import Awaitable, Callable
from decimal import Decimal

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber


async def withdraw(
    log: EventSequence, account_id: str, month: str, decide: Callable[[], Awaitable[Decimal]]
) -> bool:
    # Capture the position before reading the facts the decision depends on.
    tail = await log.get_tail_sequence_number(
        event_source_id=account_id,
        event_source_type="Account",
        event_stream_type="Transactions",
        event_stream_id=month,
    )
    amount = await decide()

    scope = ConcurrencyScope(
        sequence_number=tail,
        event_source_type="Account",
        event_stream_type="Transactions",
        event_stream_id=month,
        expects_no_matching_event=tail == EventSequenceNumber.UNAVAILABLE,
    )
    result = await log.append(
        account_id,
        MoneyWithdrawn(amount),
        event_source=AccountEventSource,
        event_stream="Transactions",
        event_stream_id=month,
        concurrency_scope=scope,
    )
    return result.is_success
```
