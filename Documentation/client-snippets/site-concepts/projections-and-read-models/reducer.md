```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class DepositMade:
    amount: Decimal


@event_type
@dataclass
class WithdrawalMade:
    amount: Decimal


@dataclass
class AccountBalance:
    balance: Decimal
    last_updated: datetime | None


@reducer(AccountBalance)
class AccountBalanceReducer:
    def deposited(self, event: DepositMade, current: AccountBalance | None, context: EventContext) -> AccountBalance:
        balance = (current.balance if current else Decimal(0)) + event.amount
        return AccountBalance(balance, context.occurred)

    def withdrawn(self, event: WithdrawalMade, current: AccountBalance | None, context: EventContext) -> AccountBalance:
        balance = (current.balance if current else Decimal(0)) - event.amount
        return AccountBalance(balance, context.occurred)
```
