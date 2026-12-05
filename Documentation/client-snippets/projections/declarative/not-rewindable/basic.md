```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecNotRewindableAuditLogEntry)
class DecNotRewindableAuditLogProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.not_rewindable()
        (
            builder.from_(DecNotRewindableUserAction)
            .set("occurred_at", from_context="occurred")
            .set("processed_at", from_context="occurred")
        )
```
