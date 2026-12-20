```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, event_type


@event_type
@dataclass
class UcUserRemoved:
    pass


# Extend the UniqueEmail declaration from the preceding example to release on removal.
def unique_email_with_removal(builder: ConstraintBuilder) -> None:
    builder.unique("UniqueEmail").on(UcUserRegistered, "email").removed_with(UcUserRemoved)


await store.event_types.register(UcUserRegistered, UcUserRemoved)
await store.constraints.register(unique_email_with_removal)
```
