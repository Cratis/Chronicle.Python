```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueEventTypeMessageProjectInitialized:
    pass


@constraint
class ConstraintsUniqueEventTypeMessageProjectInitialization:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("UniqueProjectInitialization", ConstraintsUniqueEventTypeMessageProjectInitialized)


# Translate the violation at the call site, not in the constraint declaration.
async def initialize_project(event_log: EventSequence, project_id: str) -> None:
    result = await event_log.append(project_id, ConstraintsUniqueEventTypeMessageProjectInitialized())
    for violation in result.constraint_violations:
        if violation.constraint_name == "UniqueProjectInitialization":
            raise ValueError("A project can only be initialized once.")
    result.raise_if_failed()


await store.event_types.register(ConstraintsUniqueEventTypeMessageProjectInitialized)
await store.constraints.register(ConstraintsUniqueEventTypeMessageProjectInitialization())
```
