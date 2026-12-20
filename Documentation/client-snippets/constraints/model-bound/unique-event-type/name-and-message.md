```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueEventTypeNamedUserRegistered:
    email: str
    display_name: str


@constraint
class ConstraintsModelBoundUniqueUser:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("UniqueUser", ConstraintsModelBoundUniqueEventTypeNamedUserRegistered)


# Declare the rule separately in Python and translate its violation at the call site.
async def register_user(event_log: EventSequence, user_id: str, email: str, display_name: str) -> None:
    event = ConstraintsModelBoundUniqueEventTypeNamedUserRegistered(email, display_name)
    result = await event_log.append(user_id, event)
    for violation in result.constraint_violations:
        if violation.constraint_name == "UniqueUser":
            raise ValueError("A user with this identity has already been registered.")
    result.raise_if_failed()


await store.event_types.register(ConstraintsModelBoundUniqueEventTypeNamedUserRegistered)
await store.constraints.register(ConstraintsModelBoundUniqueUser())
```
