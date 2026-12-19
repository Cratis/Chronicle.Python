```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import add_from, event_type, model_bound, set_from, subtract_from


@event_type
@dataclass
class BankAccountOpened:
    account_name: str
    initial_balance: Decimal


@event_type
@dataclass
class BankAccountRenamed:
    new_name: str


@event_type
@dataclass
class FundsDeposited:
    amount: Decimal


@event_type
@dataclass
class FundsWithdrawn:
    amount: Decimal


@model_bound
@dataclass
class BankAccount:
    id: str = ""
    name: Annotated[
        str,
        set_from(BankAccountOpened, "account_name"),
        set_from(BankAccountRenamed, "new_name"),
    ] = ""
    balance: Annotated[
        Decimal,
        set_from(BankAccountOpened, "initial_balance"),
        add_from(FundsDeposited, "amount"),
        subtract_from(FundsWithdrawn, "amount"),
    ] = Decimal(0)
```
