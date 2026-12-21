```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueMessageProjectCreated:
    name: str
    description: str


@constraint
class ConstraintsModelBoundUniqueMessageProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueProjectName").on(ConstraintsModelBoundUniqueMessageProjectCreated, "name")


# Declare the rule separately in Python and translate its violation at the call site.
async def create_project(event_log: EventSequence, project_id: str, name: str, description: str) -> None:
    result = await event_log.append(project_id, ConstraintsModelBoundUniqueMessageProjectCreated(name, description))
    for violation in result.constraint_violations:
        if violation.constraint_name == "UniqueProjectName":
            raise ValueError("A project with this name already exists.")
    result.raise_if_failed()


await store.event_types.register(ConstraintsModelBoundUniqueMessageProjectCreated)
await store.constraints.register(ConstraintsModelBoundUniqueMessageProjectName())
```
