```python
from dataclasses import dataclass

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyFirstAppendPartitionOpened:
    name: str


# The Python client has no application-wide option; ask for the check per append.
async def try_open_partition(store: EventStore, account_id: str, name: str) -> bool:
    concurrency_scope = ConcurrencyScope(
        expects_no_matching_event=True,
        event_types=(ConcurrencyFirstAppendPartitionOpened,),
    )

    result = await store.event_log.append(
        account_id,
        ConcurrencyFirstAppendPartitionOpened(name),
        concurrency_scope=concurrency_scope,
    )
    return result.is_success
```
