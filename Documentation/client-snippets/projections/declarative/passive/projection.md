```python
from cratis_chronicle import ProjectionBuilder, projection


# active=False registers the projection as passive: it is not materialized in the background.
@projection(DecPassiveUserSummary, active=False)
class DecPassiveUserSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecPassiveUserCreated)
        builder.from_(DecPassiveUserUpdated)
```
