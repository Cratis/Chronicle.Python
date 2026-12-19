```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventSequence, event_type


@event_type
@dataclass
class ConcurrencyAccountValidated:
    pass


@event_type
@dataclass
class ConcurrencyAccountProcessed:
    pass


async def process_account(log: EventSequence, account_id: str) -> None:
    # A single atomic append checks the same scope for both events.
    result = await log.append_many(
        account_id,
        [ConcurrencyAccountValidated(), ConcurrencyAccountProcessed()],
        concurrency_scope=ConcurrencyScope(
            sequence_number=30,
            event_types=(ConcurrencyAccountValidated, ConcurrencyAccountProcessed),
        ),
    )
    result.raise_if_failed()
```
