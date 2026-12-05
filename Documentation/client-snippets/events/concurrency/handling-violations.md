```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencySafeAccountOpened:
    account_name: str


async def try_open_account(store: EventStore, account_id: str, account_name: str) -> bool:
    # Expect no event for this account yet
    concurrency_scope = ConcurrencyScope(expects_no_matching_event=True)

    result = await store.event_log.append(
        account_id,
        ConcurrencySafeAccountOpened(account_name),
        concurrency_scope=concurrency_scope,
    )

    if result.concurrency_violations:
        # Each violation describes the expected vs actual sequence number
        return False

    return result.is_success
```
