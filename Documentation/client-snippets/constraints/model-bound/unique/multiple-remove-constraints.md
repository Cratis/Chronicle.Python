```python
from dataclasses import dataclass
from uuid import UUID

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueMultiRemoveUserRemoved:
    user_id: UUID


@constraint
class ConstraintsModelBoundUniqueUserIdentity:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueEmail")
            .on(ConstraintsModelBoundUniqueUserRegistered, "email")
            .removed_with(ConstraintsModelBoundUniqueMultiRemoveUserRemoved)
        )
        (
            builder.unique("UniqueUsername")
            .on(ConstraintsModelBoundUniqueUserRegistered, "username")
            .removed_with(ConstraintsModelBoundUniqueMultiRemoveUserRemoved)
        )
```
