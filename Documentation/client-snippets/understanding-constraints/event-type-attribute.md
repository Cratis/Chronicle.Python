```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, event_type


@event_type
@dataclass
class UcUserRegisteredOnce:
    email: str
    display_name: str


# Python registers the rule explicitly rather than annotating the event class.
def unique_registration(builder: ConstraintBuilder) -> None:
    builder.unique_event_type("UniqueUserRegistration", UcUserRegisteredOnce)


await store.event_types.register(UcUserRegisteredOnce)
await store.constraints.register(unique_registration)
```
