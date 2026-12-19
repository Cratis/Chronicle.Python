```python
from dataclasses import dataclass

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class ConventionPartialUserRegistered:
    email: str


@event_type
@dataclass
class ConventionPartialUserCompleted:
    first_name: str
    last_name: str
    phone: str


@from_event(ConventionPartialUserRegistered)
@from_event(ConventionPartialUserCompleted)
@dataclass
class ConventionPartialUser:
    id: str = ""
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    phone: str = ""
```
