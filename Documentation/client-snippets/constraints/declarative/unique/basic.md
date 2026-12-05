```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueProjectCreated:
    name: str


@event_type
@dataclass
class ConstraintsUniqueProjectRemoved:
    pass


@constraint
class ConstraintsUniqueProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("ConstraintsUniqueProjectName")
            .on(ConstraintsUniqueProjectCreated, "name")
            .removed_with(ConstraintsUniqueProjectRemoved)
        )
```
