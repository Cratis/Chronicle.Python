```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecJoinsChildTaskAssigned:
    task_id: str
    project_id: str


@event_type
@dataclass
class DecJoinsChildProjectCreated:
    name: str


@dataclass
class DecJoinsChildTask:
    task_id: str = ""
    project_id: str = ""
    project_name: str | None = None


@dataclass
class DecJoinsChildProjectBoard:
    tasks: list[DecJoinsChildTask] = field(default_factory=list)


@projection(DecJoinsChildProjectBoard)
class DecJoinsChildProjectBoardProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        tasks = builder.children("tasks", identified_by="task_id")
        tasks.from_(DecJoinsChildTaskAssigned, key="task_id")
        tasks.join(DecJoinsChildProjectCreated, on="project_id").set("project_name", from_="name")
```
