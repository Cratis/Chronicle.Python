```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, from_event, set_from


@event_type
@dataclass
class MbIndexAccountOpened:
    name: str
    initial_balance: Decimal


@from_event(MbIndexAccountOpened)
@dataclass
class MbIndexAccountInfo:
    id: str = ""
    name: str = ""
    balance: Annotated[Decimal, set_from(MbIndexAccountOpened, "initial_balance")] = Decimal(0)
```
