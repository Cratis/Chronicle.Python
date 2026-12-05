```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedWithEventParentKey:
    name: str


@event_type
@dataclass
class UserAddedWithEventParentKey:
    group_id: str
    user_id: str
    role: str


@dataclass
class GroupMemberWithEventParentKey:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupWithEventParentKey:
    name: str = ""
    members: list[GroupMemberWithEventParentKey] = field(default_factory=list)


@projection(GroupWithEventParentKey)
class GroupWithEventParentKeyProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedWithEventParentKey)
        members = builder.children("members", identified_by="user_id")
        members.from_(UserAddedWithEventParentKey, key="user_id", parent_key="group_id")
```
