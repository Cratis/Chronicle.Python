```python
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class DecRemoveWithJoinGroupMembership:
    group_id: str = ""
    group_name: str = ""
    group_type: str = ""
    joined_at: datetime | None = None
    role: str = ""


@dataclass
class DecRemoveWithJoinUserProfile:
    user_id: str = ""
    username: str = ""
    email: str = ""
    registered_at: datetime | None = None
    memberships: list[DecRemoveWithJoinGroupMembership] = field(default_factory=list)


@dataclass
class DecRemoveWithJoinProjectAssignment:
    project_id: str = ""
    project_name: str = ""
    priority: str = ""
    deadline: datetime | None = None
    assigned_at: datetime | None = None
    role: str = ""
    allocation: int = 0


@dataclass
class DecRemoveWithJoinDeveloperProfile:
    developer_id: str = ""
    name: str = ""
    skills: list[str] = field(default_factory=list)
    onboarded_at: datetime | None = None
    current_projects: list[DecRemoveWithJoinProjectAssignment] = field(default_factory=list)
```
