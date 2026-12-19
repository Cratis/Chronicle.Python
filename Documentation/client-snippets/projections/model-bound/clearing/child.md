```python
from dataclasses import dataclass, field
from typing import Annotated

from cratis_chronicle import children_from, event_type, from_event, set_value


@event_type
@dataclass
class MbClearingTaskListStarted:
    name: str


@event_type
@dataclass
class MbClearingTaskAdded:
    list_id: str
    task_id: str
    title: str
    due: str


@event_type
@dataclass
class MbClearingTaskDeferred:
    list_id: str
    task_id: str


@dataclass
class MbClearingTask:
    task_id: str = ""
    title: str = ""
    due: Annotated[str | None, set_value(MbClearingTaskDeferred, None)] = None


@from_event(MbClearingTaskListStarted)
@dataclass
class MbClearingTaskList:
    id: str = ""
    name: str = ""
    tasks: Annotated[
        list[MbClearingTask],
        children_from(MbClearingTaskAdded, key="task_id", parent_key="list_id"),
        children_from(MbClearingTaskDeferred, key="task_id", parent_key="list_id"),
    ] = field(default_factory=list)
```
