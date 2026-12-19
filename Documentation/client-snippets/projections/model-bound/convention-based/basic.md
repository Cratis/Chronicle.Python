```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class ConventionUserRegistered:
    name: str
    email: str
    registered_at: datetime


@from_event(ConventionUserRegistered)
@dataclass
class ConventionUser:
    id: str = ""
    name: str = ""
    email: str = ""
    registered_at: datetime | None = None
```
