```python
from dataclasses import dataclass, field
from uuid import UUID

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ProjectCreatedWithNestedChildren:
    name: str


@event_type
@dataclass
class TaskAddedWithNestedChild:
    task_id: UUID
    title: str


@event_type
@dataclass
class TaskAssignedWithNestedChild:
    task_id: UUID
    name: str
    email: str


@event_type
@dataclass
class TaskUnassignedWithNestedChild:
    task_id: UUID


@dataclass
class AssigneeForNestedChild:
    name: str = ""
    email: str = ""


@dataclass
class TaskWithNestedAssignee:
    task_id: UUID
    title: str = ""
    assignee: AssigneeForNestedChild | None = None


@dataclass
class ProjectWithDeclarativeNestedChildren:
    name: str = ""
    tasks: list[TaskWithNestedAssignee] = field(default_factory=list)


@projection(ProjectWithDeclarativeNestedChildren)
class ProjectProjectionWithDeclarativeNestedChildren:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ProjectCreatedWithNestedChildren)
        tasks = builder.children("tasks", identified_by="task_id")
        tasks.from_(TaskAddedWithNestedChild, key="task_id")

        # Python maps the task's assignee with dotted paths rather than a nested builder.
        tasks.from_(TaskAssignedWithNestedChild, key="task_id").set("assignee.name", from_="name").set(
            "assignee.email", from_="email"
        )
        tasks.from_(TaskUnassignedWithNestedChild, key="task_id").set_value("assignee", None)
```
