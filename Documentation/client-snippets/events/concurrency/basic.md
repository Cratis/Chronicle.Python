```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyAccountOpened:
    account_name: str


async def open_account(store: EventStore, account_id: str, account_name: str) -> None:
    # Scoped to the account the event is appended for (event_source_id=True is the default).
    concurrency_scope = ConcurrencyScope(sequence_number=42)

    await store.event_log.append(
        account_id,
        ConcurrencyAccountOpened(account_name),
        concurrency_scope=concurrency_scope,
    )
```
