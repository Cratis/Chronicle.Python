```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedWithDefaultParentKey:
    name: str


@event_type
@dataclass
class UserAddedWithDefaultParentKey:
    user_id: str
    role: str


@dataclass
class GroupMemberWithDefaultParentKey:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupWithDefaultParentKey:
    name: str = ""
    members: list[GroupMemberWithDefaultParentKey] = field(default_factory=list)


@projection(GroupWithDefaultParentKey)
class GroupWithDefaultParentKeyProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedWithDefaultParentKey)
        members = builder.children("members", identified_by="user_id")
        # No parent_key: the event source id identifies the parent group.
        members.from_(UserAddedWithDefaultParentKey, key="user_id")
```
