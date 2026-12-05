```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class UcDedicatedUserRegistered:
    email: str
    display_name: str


@event_type
@dataclass
class UcDedicatedUserEmailChanged:
    new_email: str


@event_type
@dataclass
class UcDedicatedUserRemoved:
    pass


@constraint
class UcDedicatedUniqueEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueEmail")
            .on(UcDedicatedUserRegistered, "email")
            .on(UcDedicatedUserEmailChanged, "new_email")
            .ignore_casing()
            .removed_with(UcDedicatedUserRemoved)
        )
```
