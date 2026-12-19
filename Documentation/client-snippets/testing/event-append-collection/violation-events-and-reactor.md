```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventContext, EventStore, constraint, event_type, reactor


@event_type
@dataclass
class UniqueValueRecorded:
    unique_value: str


@event_type
@dataclass
class UniqueValueFollowUp:
    unique_value: str


@constraint
class UniqueValueFollowUpConstraint:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueFollowUpValue").on(UniqueValueFollowUp, "unique_value")


@reactor
class UniqueValueReactor:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def unique_value_recorded(self, event: UniqueValueRecorded, context: EventContext) -> None:
        result = await self._store.event_log.append(context.event_source_id, UniqueValueFollowUp(event.unique_value))
        # A duplicate is a refused append, not an exception or a stored follow-up event.
        if not any(violation.constraint_name == "UniqueFollowUpValue" for violation in result.constraint_violations):
            result.raise_if_failed()
```
