```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedForChildren:
    name: str
    description: str


@event_type
@dataclass
class UserAddedToGroupForChildren:
    user_id: str
    role: str


@event_type
@dataclass
class UserRoleChangedForChildren:
    user_id: str
    role: str


@event_type
@dataclass
class UserRemovedFromGroupForChildren:
    user_id: str


@dataclass
class GroupMemberForChildren:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupForChildren:
    name: str = ""
    description: str = ""
    members: list[GroupMemberForChildren] = field(default_factory=list)


@projection(GroupForChildren)
class GroupProjectionForChildren:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedForChildren)
        members = builder.children("members", identified_by="user_id")
        members.from_(UserAddedToGroupForChildren, key="user_id")
        members.from_(UserRoleChangedForChildren, key="user_id")
        members.removed_with(UserRemovedFromGroupForChildren, key="user_id")
```
