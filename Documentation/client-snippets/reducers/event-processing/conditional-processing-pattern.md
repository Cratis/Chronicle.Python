```python
import uuid
from dataclasses import dataclass, replace
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reducer


@event_type
@dataclass
class AccountOpened:
    account_id: uuid.UUID


@event_type
@dataclass
class DepositMade:
    amount: Decimal


@event_type
@dataclass
class AccountClosed:
    pass


@dataclass
class Account:
    account_id: uuid.UUID
    balance: Decimal
    is_active: bool


@reducer(Account)
class AccountReducer:
    def opened(self, event: AccountOpened, current: Account | None, context: EventContext) -> Account:
        return Account(event.account_id, Decimal(0), True)

    def deposit_made(self, event: DepositMade, current: Account | None, context: EventContext) -> Account | None:
        # Skip if account doesn't exist or is not active
        if current is None or not current.is_active:
            return current
        return replace(current, balance=current.balance + event.amount)

    def closed(self, event: AccountClosed, current: Account | None, context: EventContext) -> Account | None:
        if current is None:
            return None
        return replace(current, is_active=False)
```
