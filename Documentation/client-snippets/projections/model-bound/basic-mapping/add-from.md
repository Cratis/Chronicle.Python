```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import add_from, event_type, model_bound, set_from


@event_type
@dataclass
class AccountOpenedForDeposits:
    initial_balance: Decimal


@event_type
@dataclass
class DepositMadeForBalance:
    amount: Decimal


@model_bound
@dataclass
class DepositAccount:
    id: str = ""
    balance: Annotated[
        Decimal,
        set_from(AccountOpenedForDeposits, "initial_balance"),
        add_from(DepositMadeForBalance, "amount"),
    ] = Decimal(0)
```
