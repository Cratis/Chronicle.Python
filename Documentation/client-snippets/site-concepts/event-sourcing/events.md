```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type


@event_type
@dataclass
class AccountOpened:
    owner: str
    initial_balance: Decimal


@event_type
@dataclass
class DepositMade:
    amount: Decimal


@event_type
@dataclass
class WithdrawalMade:
    amount: Decimal
```
