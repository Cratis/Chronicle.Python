```python
from dataclasses import dataclass

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class UserRegisteredForProfile:
    name: str
    email: str


@from_event(UserRegisteredForProfile)
@dataclass
class UserProfile:
    id: str = ""
    name: str = ""
    email: str = ""
```
