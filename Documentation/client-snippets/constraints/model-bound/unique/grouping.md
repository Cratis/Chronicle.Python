```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueUserRegistered:
    email: str
    display_name: str


@event_type
@dataclass
class ConstraintsModelBoundUniqueUserEmailChanged:
    new_email: str


@constraint
class ConstraintsModelBoundUniqueEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueEmail")
            .on(ConstraintsModelBoundUniqueUserRegistered, "email")
            .on(ConstraintsModelBoundUniqueUserEmailChanged, "new_email")
        )
```
