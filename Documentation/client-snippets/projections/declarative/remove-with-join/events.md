```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class DecRemoveWithJoinUserRegistered:
    username: str
    email: str


@event_type
@dataclass
class DecRemoveWithJoinUserJoinedGroup:
    user_id: str
    group_id: str
    role: str


@event_type
@dataclass
class DecRemoveWithJoinUserLeftGroup:
    user_id: str
    group_id: str


@event_type
@dataclass
class DecRemoveWithJoinGroupCreated:
    group_name: str
    group_type: str


@event_type
@dataclass
class DecRemoveWithJoinGroupDisbanded:
    pass


@event_type
@dataclass
class DecRemoveWithJoinDeveloperOnboarded:
    name: str
    skills: list[str]


@event_type
@dataclass
class DecRemoveWithJoinDeveloperAssignedToProject:
    developer_id: str
    project_id: str
    role: str
    allocation: int


@event_type
@dataclass
class DecRemoveWithJoinDeveloperUnassignedFromProject:
    developer_id: str
    project_id: str


@event_type
@dataclass
class DecRemoveWithJoinProjectInitiated:
    project_name: str
    priority: str
    deadline: datetime


@event_type
@dataclass
class DecRemoveWithJoinProjectCancelled:
    pass


@event_type
@dataclass
class DecRemoveWithJoinProjectCompleted:
    pass
```
