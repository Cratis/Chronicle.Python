```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, EventStreamDefinition, event_source, event_type, reactor
from cratis_chronicle.event_sources import event_source_definition_of


@event_type
@dataclass
class MoneyDeposited:
    amount: Decimal


TRANSACTIONS = EventStreamDefinition("Transactions")


@event_source(name="Account", streams=(EventStreamDefinition("Onboarding"), TRANSACTIONS))
class AccountEventSource:
    pass


ACCOUNT = event_source_definition_of(AccountEventSource)


@reactor
class StatementReactor:
    async def deposited(self, event: MoneyDeposited, context: EventContext) -> None:
        # Python checks the declared route in the handler, not at delivery.
        if (context.event_source_type, context.event_stream_type) != (ACCOUNT.name, TRANSACTIONS.name):
            return
        print("Deposit recorded in the transactions stream")
```
