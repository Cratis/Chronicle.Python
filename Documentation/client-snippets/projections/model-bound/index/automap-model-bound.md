```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class MbIndexAutoMapAccountOpened:
    name: str
    balance: Decimal


@from_event(MbIndexAutoMapAccountOpened)
@dataclass
class MbIndexAutoMapMbAccountInfo:
    id: str = ""
    name: str = ""  # Automatically mapped from MbIndexAutoMapAccountOpened.name
    balance: Decimal = Decimal(0)  # Automatically mapped from MbIndexAutoMapAccountOpened.balance
```
