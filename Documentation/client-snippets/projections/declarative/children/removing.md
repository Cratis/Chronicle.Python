```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedWithRemoval:
    name: str


@event_type
@dataclass
class UserAddedWithRemoval:
    user_id: str
    role: str


@event_type
@dataclass
class UserRemovedWithRemoval:
    user_id: str


@dataclass
class GroupMemberWithRemoval:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupWithRemoval:
    name: str = ""
    members: list[GroupMemberWithRemoval] = field(default_factory=list)


@projection(GroupWithRemoval)
class GroupWithRemovalProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedWithRemoval)
        members = builder.children("members", identified_by="user_id")
        members.from_(UserAddedWithRemoval, key="user_id")
        members.removed_with(UserRemovedWithRemoval, key="user_id")
```
