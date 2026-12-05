```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class UserRegistered:
    username: str
    email: str


@constraint
class UniqueUsername:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("unique-username").on(UserRegistered, "username")


async def register(event_log: EventSequence, user_id: str, username: str, email: str) -> str | None:
    result = await event_log.append(user_id, UserRegistered(username, email))
    if result.is_success:
        return None

    # The kernel rejected the append, so this holds for every writer, not only this one.
    if result.constraint_violations:
        return result.constraint_violations[0].message
    return "The user could not be registered."
```
