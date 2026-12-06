```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, ConcurrencyDimensions, EventStreamDefinition, event_source, event_type


@event_source(
    description="Bank account",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition(
            "Transactions",
            "Money movements",
            ConcurrencyDimensions.EVENT_SOURCE_ID | ConcurrencyDimensions.EVENT_STREAM_ID,
        ),
    ),
)
class AccountEventSource:
    pass


@event_type
@dataclass
class MoneyDeposited:
    amount: int


artifacts = Artifacts.of([AccountEventSource, MoneyDeposited])
await store.register(artifacts)

result = await store.event_log.append(
    "account-42",
    MoneyDeposited(100),
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id="2025",
)
result.raise_if_failed()

from cratis_chronicle import EventSourceDefinition, Routed

await store.event_sources.register(EventSourceDefinition("Audit"))
batch = await store.event_log.append_many(
    "account-42",
    [MoneyDeposited(50), Routed(MoneyDeposited(25), event_source="Audit")],
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id="2025",
)
batch.raise_if_failed()
```
