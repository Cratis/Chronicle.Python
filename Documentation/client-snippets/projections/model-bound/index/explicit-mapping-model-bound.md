```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class MbIndexExplicitAccountOpened:
    name: str
    initial_balance: Decimal


@model_bound
@dataclass
class MbIndexExplicitMbAccountInfo:
    id: str = ""
    name: Annotated[str, set_from(MbIndexExplicitAccountOpened, "name")] = ""
    balance: Annotated[Decimal, set_from(MbIndexExplicitAccountOpened, "initial_balance")] = Decimal(0)
```
