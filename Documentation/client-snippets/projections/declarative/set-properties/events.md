```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@dataclass
class DecSetPropsCustomer:
    name: str
    email: str


@event_type
@dataclass
class DecSetPropsAccountOpened:
    number: str
    owner: DecSetPropsCustomer
    timestamp: datetime


@event_type
@dataclass
class DecSetPropsMoneyDeposited:
    amount: float
    timestamp: datetime
```
