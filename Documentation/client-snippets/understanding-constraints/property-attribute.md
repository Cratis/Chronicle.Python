```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, event_type


@event_type
@dataclass
class UcUserRegistered:
    email: str
    display_name: str


# Python registers the rule explicitly rather than annotating the event field.
def unique_email(builder: ConstraintBuilder) -> None:
    builder.unique("UniqueEmail").on(UcUserRegistered, "email")


await store.event_types.register(UcUserRegistered)
await store.constraints.register(unique_email)
```
