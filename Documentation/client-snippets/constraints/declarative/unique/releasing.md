```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueOrderPlaced:
    reference: str


@event_type
@dataclass
class ConstraintsUniqueOrderCancelled:
    pass


@constraint
class ConstraintsUniqueOrderReference:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("ConstraintsUniqueOrderReference")
            .on(ConstraintsUniqueOrderPlaced, "reference")
            .removed_with(ConstraintsUniqueOrderCancelled)
        )
```
