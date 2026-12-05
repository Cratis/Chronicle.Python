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
        current_balance = current.balance if current else Decimal(0)
        return AccountBalance(current_balance + event.amount, context.occurred)

    def withdrawal_made(
        self, event: WithdrawalMade, current: AccountBalance | None, context: EventContext
    ) -> AccountBalance:
        current_balance = current.balance if current else Decimal(0)
        return AccountBalance(current_balance - event.amount, context.occurred)
```
