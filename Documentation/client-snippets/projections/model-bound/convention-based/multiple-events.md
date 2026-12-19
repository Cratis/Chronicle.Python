```python
from dataclasses import dataclass

from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class ConventionUserProfileCreated:
    name: str
    email: str


@event_type
@dataclass
class ConventionUserProfileUpdated:
    name: str
    email: str
    phone: str


@from_event(ConventionUserProfileCreated)
@from_event(ConventionUserProfileUpdated)
@dataclass
class ConventionUserProfile:
    id: str = ""
    name: str = ""
    email: str = ""
    phone: str = ""
```
