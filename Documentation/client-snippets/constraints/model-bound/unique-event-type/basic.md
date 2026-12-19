```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueEventTypeUserRegistered:
    email: str
    display_name: str


# Python has no event attributes; the constraint builder declares the same rule.
@constraint
class ConstraintsModelBoundUniqueEventTypeUserRegistration:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type(
            "ConstraintsModelBoundUniqueEventTypeUserRegistered", ConstraintsModelBoundUniqueEventTypeUserRegistered
        )
```
