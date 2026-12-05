```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueEventTypeProjectInitialized:
    pass


@constraint
class ConstraintsUniqueEventTypeProjectInitialization:
    def define(self, builder: ConstraintBuilder) -> None:
        # The Python builder always takes a constraint name.
        builder.unique_event_type(
            "ConstraintsUniqueEventTypeProjectInitialization", ConstraintsUniqueEventTypeProjectInitialized
        )
```
