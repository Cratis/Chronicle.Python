```python
from decimal import Decimal

from cratis_chronicle import EventSequence, UnknownEventSourceError, UnknownEventStreamError


async def deposit(log: EventSequence, account_id: str, amount: Decimal, stream: str, month: str) -> str:
    try:
        result = await log.append(
            account_id,
            MoneyDeposited(amount),
            event_source=AccountEventSource,
            event_stream=stream,
            event_stream_id=month,
        )
    except UnknownEventStreamError:
        return f"{stream!r} is not a stream of the Account event source"
    except UnknownEventSourceError:
        return "Account is not registered with this event store"
    return "Deposited" if result.is_success else "Rejected by the kernel"
```
