```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueProjectCreated:
    name: str
    description: str


# Python has no property attributes; the constraint builder declares the same rule.
@constraint
class ConstraintsModelBoundUniqueProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("ConstraintsModelBoundUniqueProjectName").on(ConstraintsModelBoundUniqueProjectCreated, "name")
```
