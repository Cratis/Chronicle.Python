```python
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, constraint, event_type


@event_type
@dataclass
class ConstraintsUniqueSeveralInvitationSent:
    email_address: str


@event_type
@dataclass
class ConstraintsUniqueSeveralInvitationAccepted:
    pass


@event_type
@dataclass
class ConstraintsUniqueSeveralInvitationRevoked:
    pass


@event_type
@dataclass
class ConstraintsUniqueSeveralInvitationExpired:
    pass


@constraint
class ConstraintsUniqueSeveralInvitedAddress:
    def define(self, builder: ConstraintBuilder) -> None:
        (
            builder.unique("ConstraintsUniqueSeveralInvitedAddress")
            .on(ConstraintsUniqueSeveralInvitationSent, "email_address")
            .removed_with(ConstraintsUniqueSeveralInvitationAccepted)
            .removed_with(ConstraintsUniqueSeveralInvitationRevoked)
            .removed_with(ConstraintsUniqueSeveralInvitationExpired)
        )
```
