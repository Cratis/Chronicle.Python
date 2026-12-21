```python
from dataclasses import dataclass

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class ConventionUserRegisteredWithKey:
    user_id: str
    name: str
    email: str


@from_event(ConventionUserRegisteredWithKey, key="user_id")
@dataclass
class ConventionUserById:
    id: str = ""
    name: str = ""
    email: str = ""
```
