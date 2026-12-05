```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class GroupCreatedWithMultipleCollections:
    name: str


@event_type
@dataclass
class MemberAddedToGroup:
    user_id: str
    role: str


@event_type
@dataclass
class TaskAssignedToGroup:
    task_id: str
    title: str


@dataclass
class GroupMemberInMultipleCollections:
    user_id: str = ""
    role: str = ""


@dataclass
class GroupTaskInMultipleCollections:
    task_id: str = ""
    title: str = ""


@dataclass
class GroupWithMultipleCollections:
    name: str = ""
    members: list[GroupMemberInMultipleCollections] = field(default_factory=list)
    tasks: list[GroupTaskInMultipleCollections] = field(default_factory=list)


@projection(GroupWithMultipleCollections)
class GroupWithMultipleCollectionsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GroupCreatedWithMultipleCollections)
        builder.children("members", identified_by="user_id").from_(MemberAddedToGroup, key="user_id")
        builder.children("tasks", identified_by="task_id").from_(TaskAssignedToGroup, key="task_id")
```
