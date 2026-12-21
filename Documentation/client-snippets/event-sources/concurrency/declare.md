```python
from cratis_chronicle import ConcurrencyDimensions, EventStreamDefinition, event_source


@event_source(
    name="Account",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition("Onboarding"),
        EventStreamDefinition(
            "Transactions",
            concurrency=(
                ConcurrencyDimensions.EVENT_SOURCE_ID
                | ConcurrencyDimensions.EVENT_STREAM_TYPE
                | ConcurrencyDimensions.EVENT_STREAM_ID
            ),
        ),
    ),
)
class AccountEventSource:
    pass


await store.event_sources.register(AccountEventSource)

# No explicit scope: the definition makes the client check this account's Transactions stream for this month.
result = await store.event_log.append(
    account_id,
    MoneyDeposited(amount),
    event_source=AccountEventSource,
    event_stream="Transactions",
    event_stream_id=month,
)
result.raise_if_failed()
```
