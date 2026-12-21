```python
from decimal import Decimal

from cratis_chronicle import EventSequence


async def deposit(log: EventSequence, account_id: str, month: str, amount: Decimal) -> bool:
    result = await log.append(
        account_id,
        MoneyDeposited(amount),
        event_source=AccountEventSource,
        event_stream="Transactions",
        event_stream_id=month,
    )
    if result.concurrency_violations:
        # Nothing was appended. Read the new state and decide again before retrying.
        return False
    return result.is_success
```
