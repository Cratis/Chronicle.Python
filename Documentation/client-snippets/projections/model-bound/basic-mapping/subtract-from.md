```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import add_from, event_type, model_bound, set_from, subtract_from


@event_type
@dataclass
class BalanceAccountOpened:
    initial_balance: Decimal


@event_type
@dataclass
class BalanceDepositMade:
    amount: Decimal


@event_type
@dataclass
class BalanceWithdrawalMade:
    amount: Decimal


@model_bound
@dataclass
class BalanceAccount:
    id: str = ""
    balance: Annotated[
        Decimal,
        set_from(BalanceAccountOpened, "initial_balance"),
        add_from(BalanceDepositMade, "amount"),
        subtract_from(BalanceWithdrawalMade, "amount"),
    ] = Decimal(0)
```
