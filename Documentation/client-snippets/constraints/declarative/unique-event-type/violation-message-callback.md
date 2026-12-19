```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueEventTypeCallbackProjectInitialized:
    pass


@constraint
class ConstraintsUniqueEventTypeCallbackProjectInitialization:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("UniqueProjectInitialization", ConstraintsUniqueEventTypeCallbackProjectInitialized)


# Format the returned violation in the caller instead of registering a callback.
async def initialize_project(event_log: EventSequence, project_id: str) -> None:
    result = await event_log.append(project_id, ConstraintsUniqueEventTypeCallbackProjectInitialized())
    for violation in result.constraint_violations:
        if violation.constraint_name == "UniqueProjectInitialization":
            raise ValueError(f"{violation.constraint_name}: the project has already been initialized.")
    result.raise_if_failed()


await store.event_types.register(ConstraintsUniqueEventTypeCallbackProjectInitialized)
await store.constraints.register(ConstraintsUniqueEventTypeCallbackProjectInitialization())
```
