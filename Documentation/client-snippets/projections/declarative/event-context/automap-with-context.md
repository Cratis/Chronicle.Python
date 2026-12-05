```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecEventContextUserAction:
    user_id: str
    action_type: str


@projection(DecEventContextAuditEntry)
class DecEventContextAuditTrailProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # user_id and action_type are auto-mapped; the rest comes from the event context.
        (
            builder.from_(DecEventContextUserAction)
            .set("event_id", from_context="sequence_number")
            .set("occurred_at", from_context="occurred")
            .set("correlation_id", from_context="correlation_id")
        )
```
