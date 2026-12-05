```python
import uuid
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsPersonAliasedTo:
    target: uuid.UUID


@event_type
@dataclass
class ConstraintsPersonErased:
    pass


@constraint
class ConstraintsPersonTerminalOutcome:
    # One constraint over both event types: at most one event drawn from
    # { ConstraintsPersonAliasedTo, ConstraintsPersonErased } per person. A person merged away
    # can no longer be erased, and neither event can occur twice.
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("PersonTerminal", ConstraintsPersonAliasedTo, ConstraintsPersonErased)
```
