```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, concept, constraint, event_type


@concept
@dataclass(frozen=True)
class ConstraintsModelBoundUniqueEmailAddress:
    value: str


@event_type
@dataclass
class ConstraintsModelBoundUniqueAuthorRegistered:
    email: ConstraintsModelBoundUniqueEmailAddress


# The concept is stored as its plain value, so the constraint compares email strings.
@constraint
class ConstraintsModelBoundUniqueAuthorEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueAuthorEmail").on(ConstraintsModelBoundUniqueAuthorRegistered, "email")
```
