```python
from cratis_chronicle import ConcurrencyDimensions, EventStreamDefinition, event_source


@event_source(
    name="Account",
    description="A customer's bank account",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition("Onboarding", "Opening the account and verifying the customer"),
        EventStreamDefinition(
            "Transactions",
            "Deposits and withdrawals, one stream per month",
            ConcurrencyDimensions.EVENT_SOURCE_ID
            | ConcurrencyDimensions.EVENT_STREAM_TYPE
            | ConcurrencyDimensions.EVENT_STREAM_ID,
        ),
    ),
)
class AccountEventSource:
    pass
```
