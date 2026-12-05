```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class DecPassiveUserCreated:
    name: str
    email: str


@event_type
@dataclass
class DecPassiveUserUpdated:
    name: str
    email: str


@event_type
@dataclass
class DecPassiveUserLoggedIn:
    login_time: datetime
```
