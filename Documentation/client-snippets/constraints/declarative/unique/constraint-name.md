```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueNamedUserRegistered:
    email: str


@constraint
class ConstraintsUniqueNamedEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueEmail").on(ConstraintsUniqueNamedUserRegistered, "email")
```
