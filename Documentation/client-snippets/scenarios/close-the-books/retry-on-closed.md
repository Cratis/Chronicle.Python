```python
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventLog, event_type


@event_type
@dataclass
class CloseTheBooksEntryPosted:
    period: str
    amount: Decimal


async def post_entry(
    event_log: EventLog,
    current_period: Callable[[str], Awaitable[str]],
    ledger_id: str,
    amount: Decimal,
) -> AppendResult:
    # Use a ledger whose stream-closing rule is already registered.
    for _ in range(3):
        period = await current_period(ledger_id)
        result = await event_log.append(
            ledger_id,
            CloseTheBooksEntryPosted(period, amount),
            event_stream_type="ledger",
            event_stream_id=period,
        )
        if not any(violation.constraint_name == "closed-stream" for violation in result.constraint_violations):
            break

    return result
```
