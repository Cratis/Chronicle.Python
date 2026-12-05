```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class GroupCreatedForChildEvents:
    name: str
    description: str


@event_type
@dataclass
class UserAddedToGroupForChildEvents:
    user_id: str
    role: str


@event_type
@dataclass
class UserRoleChangedForChildEvents:
    user_id: str
    role: str


@event_type
@dataclass
class UserRemovedFromGroupForChildEvents:
    user_id: str
```
