```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueCallbackProjectCreated:
    name: str


@constraint
class ConstraintsUniqueCallbackProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueProjectName").on(ConstraintsUniqueCallbackProjectCreated, "name")


# Format the returned violation in the caller instead of registering a callback.
async def create_project(event_log: EventSequence, project_id: str, name: str) -> None:
    result = await event_log.append(project_id, ConstraintsUniqueCallbackProjectCreated(name))
    for violation in result.constraint_violations:
        if violation.constraint_name == "UniqueProjectName":
            rejected_name = violation.details.get("PropertyValue", name)
            raise ValueError(f"A project named {rejected_name!r} already exists.")
    result.raise_if_failed()


await store.event_types.register(ConstraintsUniqueCallbackProjectCreated)
await store.constraints.register(ConstraintsUniqueCallbackProjectName())
```
