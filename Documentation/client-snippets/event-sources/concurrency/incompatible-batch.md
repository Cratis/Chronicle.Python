```python
from decimal import Decimal

from cratis_chronicle import AppendManyResult, EventSequence, Routed


async def post_two_months(log: EventSequence, account_id: str, january: Decimal, february: Decimal) -> AppendManyResult:
    # Use a kernel that supports scope conjunctions; Python does not preflight this capability.
    return await log.append_many(
        account_id,
        [
            Routed(MoneyDeposited(january), event_stream_id="2026-01"),
            Routed(MoneyDeposited(february), event_stream_id="2026-02"),
        ],
        event_source=AccountEventSource,
        event_stream="Transactions",
    )
```
