```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueEventTypeNamedProjectInitialized:
    pass


@constraint
class ConstraintsUniqueEventTypeNamedProjectInitialization:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("UniqueProjectInitialization", ConstraintsUniqueEventTypeNamedProjectInitialized)
```
