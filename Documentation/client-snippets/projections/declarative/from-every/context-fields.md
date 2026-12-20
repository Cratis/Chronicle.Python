```python
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AccountTouchedDeclarativeEvery:
    reason: str


@dataclass
class AccountAuditDeclarativeEvery:
    last_updated: datetime | None = None
    last_event_sequence: int = 0
    last_correlation_id: UUID | None = None


@projection(AccountAuditDeclarativeEvery)
class AccountAuditDeclarativeEveryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Python attaches the audit mappings to each event type that should update them.
        (
            builder.from_(AccountTouchedDeclarativeEvery)
            .set("last_updated", from_context="occurred")
            .set("last_event_sequence", from_context="sequence_number")
            .set("last_correlation_id", from_context="correlation_id")
        )
```
