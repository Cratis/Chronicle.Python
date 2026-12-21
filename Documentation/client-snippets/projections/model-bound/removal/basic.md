```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, model_bound, removed_with, set_from


@event_type
@dataclass
class MbRemovalAccountOpened:
    name: str
    balance: Decimal


@event_type
@dataclass
class MbRemovalAccountClosed:
    pass


@removed_with(MbRemovalAccountClosed)
@model_bound
@dataclass
class MbRemovalAccount:
    id: str = ""
    name: Annotated[str, set_from(MbRemovalAccountOpened, "name")] = ""
    balance: Annotated[Decimal, set_from(MbRemovalAccountOpened, "balance")] = Decimal(0)
```
