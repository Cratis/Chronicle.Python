```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueCasingUserRegistered:
    email: str


@constraint
class ConstraintsUniqueCasingEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("ConstraintsUniqueCasingEmail").on(
            ConstraintsUniqueCasingUserRegistered, "email"
        ).ignore_casing()
```
