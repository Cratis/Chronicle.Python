```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class AccountOpened:
    owner: str


# At most one AccountOpened is ever appended for the same event source.
@constraint
class AccountOpenedOnce:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("account-opened-once", AccountOpened)
```
