```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, reducer


@dataclass
class DepositTotal:
    amount: Decimal


@reducer(DepositTotal)
class DepositTotalReducer:
    def deposited(
        self, event: MoneyDeposited, current: DepositTotal | None, context: EventContext
    ) -> DepositTotal | None:
        # Python checks the declared route in the handler, not at delivery.
        if (context.event_source_type, context.event_stream_type) != (ACCOUNT.name, TRANSACTIONS.name):
            return current
        return DepositTotal((current.amount if current else Decimal(0)) + event.amount)
```
