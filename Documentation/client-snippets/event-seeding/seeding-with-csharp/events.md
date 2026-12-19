```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type


@event_type
@dataclass
class EvtSeedingUserRegistered:
    email: str
    display_name: str


@event_type
@dataclass
class EvtSeedingEmailVerified:
    email: str


@event_type
@dataclass
class EvtSeedingProfileUpdated:
    display_name: str


@event_type
@dataclass
class EvtSeedingOrderPlaced:
    user_id: str
    amount: Decimal
```
