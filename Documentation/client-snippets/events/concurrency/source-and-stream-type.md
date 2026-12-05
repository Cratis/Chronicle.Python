```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyAccountSettingsUpdated:
    settings: str


async def update_account_settings(store: EventStore, account_id: str, settings: str) -> None:
    concurrency_scope = ConcurrencyScope(
        sequence_number=10,
        event_source_type="BankAccount",
        event_stream_type="AccountManagement",
    )

    await store.event_log.append(
        account_id,
        ConcurrencyAccountSettingsUpdated(settings),
        event_source_type="BankAccount",
        event_stream_type="AccountManagement",
        concurrency_scope=concurrency_scope,
    )
```
