```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecEventContextUserActivity)
class DecEventContextUserActivityProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(DecEventContextUserLoggedIn)
            .set_from_event_source_id("user_id")
            .set("last_login", from_context="occurred")
        )
        (
            builder.from_(DecEventContextUserPerformedAction)
            .set_from_event_source_id("user_id")
            .set("last_activity", from_context="occurred")
        )
```
