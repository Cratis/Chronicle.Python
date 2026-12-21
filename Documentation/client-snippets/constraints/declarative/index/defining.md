```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class WorkspaceProjectCreated:
    name: str


@event_type
@dataclass
class WorkspaceProjectRemoved:
    pass


@constraint
class ConstraintsDeclarativeIndexUniqueProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("ConstraintsDeclarativeIndexUniqueProjectName")
            .on(WorkspaceProjectCreated, "name")
            .removed_with(WorkspaceProjectRemoved)
        )
```
