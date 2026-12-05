```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsDeclarativeIndexProjectCreated:
    name: str


@event_type
@dataclass
class ConstraintsDeclarativeIndexProjectRemoved:
    pass


@constraint
class ConstraintsDeclarativeIndexUniqueProjectName:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("ConstraintsDeclarativeIndexUniqueProjectName")
            .on(ConstraintsDeclarativeIndexProjectCreated, "name")
            .removed_with(ConstraintsDeclarativeIndexProjectRemoved)
        )
```
