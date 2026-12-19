```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedWithContextParentKey:
    name: str


@event_type
@dataclass
class UserAddedWithContextParentKey:
    user_id: str
    role: str


@dataclass
class GroupMemberWithContextParentKey:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupWithContextParentKey:
    name: str = ""
    members: list[GroupMemberWithContextParentKey] = field(default_factory=list)


@projection(GroupWithContextParentKey)
class GroupWithContextParentKeyProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedWithContextParentKey)
        members = builder.children("members", identified_by="user_id")
        members.from_(UserAddedWithContextParentKey, key="user_id", parent_key="$eventContext(eventSourceId)")
```
