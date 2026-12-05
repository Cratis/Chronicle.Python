```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecNotRewindableUserLoginAttempt:
    user_id: str
    succeeded: bool


@event_type
@dataclass
class DecNotRewindablePermissionChange:
    user_id: str
    permission: str


@dataclass
class DecNotRewindableSecurityAuditEntry:
    audited_at: datetime | None = None
    sequence_number: int = 0


@projection(DecNotRewindableSecurityAuditEntry)
class DecNotRewindableSecurityAuditProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.not_rewindable()
        for event_class in (DecNotRewindableUserLoginAttempt, DecNotRewindablePermissionChange):
            (
                builder.from_(event_class)
                .set("audited_at", from_context="occurred")
                .set("sequence_number", from_context="sequence_number")
            )
```
