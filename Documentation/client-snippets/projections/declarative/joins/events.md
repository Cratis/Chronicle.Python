```python
from dataclasses import dataclass

from cratis_chronicle import event_type


# User stream events
@event_type
@dataclass
class DecJoinsUserCreated:
    name: str
    email: str


@event_type
@dataclass
class DecJoinsUserAssignedToGroup:
    user_id: str
    group_id: str


# Group stream events
@event_type
@dataclass
class DecJoinsGroupCreated:
    name: str
    description: str


@event_type
@dataclass
class DecJoinsGroupRenamed:
    new_name: str
```
