```python
from decimal import Decimal

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber, Routed


async def post_two_months(log: EventSequence, account_id: str, january: Decimal, february: Decimal) -> bool:
    # Guard the Transactions stream across all months of this account.
    tail = await log.get_tail_sequence_number(event_source_id=account_id, event_stream_type="Transactions")
    scope = ConcurrencyScope(
        sequence_number=tail,
        event_stream_type="Transactions",
        expects_no_matching_event=tail == EventSequenceNumber.UNAVAILABLE,
    )
    result = await log.append_many(
        account_id,
        [
            Routed(MoneyDeposited(january), event_stream_id="2026-01"),
            Routed(MoneyDeposited(february), event_stream_id="2026-02"),
        ],
        event_source=AccountEventSource,
        event_stream="Transactions",
        concurrency_scope=scope,
    )
    return result.is_success
```
