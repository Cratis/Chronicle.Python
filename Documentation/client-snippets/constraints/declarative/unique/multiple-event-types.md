```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueUserRegistered:
    email: str


@event_type
@dataclass
class ConstraintsUniqueUserEmailChanged:
    new_email: str


@event_type
@dataclass
class ConstraintsUniqueUserRemoved:
    pass


@constraint
class ConstraintsUniqueEmailAcrossEvents:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueEmail")
            .on(ConstraintsUniqueUserRegistered, "email")
            .on(ConstraintsUniqueUserEmailChanged, "new_email")
            .removed_with(ConstraintsUniqueUserRemoved)
        )
```
