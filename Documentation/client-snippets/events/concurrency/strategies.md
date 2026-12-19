```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventSequence, event_type


@event_type
@dataclass
class ConcurrencyAccountNameChanged:
    new_name: str


async def update_account(log: EventSequence, account_id: str, new_name: str) -> None:
    # Read the tail explicitly in Python. An unavailable tail skips the check by default.
    tail = await log.get_tail_sequence_number(event_source_id=account_id)
    result = await log.append(
        account_id,
        ConcurrencyAccountNameChanged(new_name),
        concurrency_scope=ConcurrencyScope(sequence_number=tail),
    )
    result.raise_if_failed()
```
