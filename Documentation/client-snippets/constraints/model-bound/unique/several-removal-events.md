```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsModelBoundUniqueSeveralInvitationAccepted:
    pass


@event_type
@dataclass
class ConstraintsModelBoundUniqueSeveralInvitationRevoked:
    pass


@event_type
@dataclass
class ConstraintsModelBoundUniqueSeveralInvitationExpired:
    pass


@constraint
class ConstraintsModelBoundUniqueInvitedEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("UniqueInvitedEmail")
            .on(ConstraintsModelBoundUniqueInvitationSent, "email")
            .removed_with(ConstraintsModelBoundUniqueSeveralInvitationAccepted)
            .removed_with(ConstraintsModelBoundUniqueSeveralInvitationRevoked)
            .removed_with(ConstraintsModelBoundUniqueSeveralInvitationExpired)
        )
```
