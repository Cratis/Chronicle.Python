```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class TaskAddedForNestedChildren:
    task_id: str
    title: str


@event_type
@dataclass
class TaskAssignedForNestedChildren:
    task_id: str
    name: str
    email: str


@event_type
@dataclass
class TaskUnassignedForNestedChildren:
    task_id: str


@dataclass
class TaskAssigneeNestedChild:
    name: str = ""
    email: str = ""


@dataclass
class ProjectTaskWithNestedAssignee:
    task_id: str = ""
    title: str = ""
    assignee: TaskAssigneeNestedChild | None = None


@dataclass
class ProjectWithNestedChildren:
    id: str = ""
    name: str = ""
    tasks: list[ProjectTaskWithNestedAssignee] = field(default_factory=list)


@projection(ProjectWithNestedChildren)
class ProjectWithNestedChildrenProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        tasks = builder.children("tasks", identified_by="task_id")
        tasks.from_(TaskAddedForNestedChildren, key="task_id")
        # For an existing task, Python maps assignee paths directly instead of declaring a nested scope.
        (
            tasks.from_(TaskAssignedForNestedChildren, key="task_id")
            .set("assignee.name", from_="name")
            .set("assignee.email", from_="email")
        )
        tasks.from_(TaskUnassignedForNestedChildren, key="task_id").set_value("assignee", None)
```
