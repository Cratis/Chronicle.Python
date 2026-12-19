```python
from dataclasses import dataclass
from uuid import UUID

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueUserRemoved:
    user_id: UUID


@constraint
class ConstraintsModelBoundUniqueEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueEmail")
            .on(ConstraintsModelBoundUniqueUserRegistered, "email")
            .removed_with(ConstraintsModelBoundUniqueUserRemoved)
        )
```
