```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecJoinsUser)
class DecJoinsUserProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecJoinsUserCreated)
        builder.from_(DecJoinsUserAssignedToGroup, key="user_id").set_from_event_source_id("group_id")
        (
            builder.join(DecJoinsGroupCreated, on="group_id")
            .set("group_name", from_="name")
            .set("group_description", from_="description")
        )
        builder.join(DecJoinsGroupRenamed, on="group_id").set("group_name", from_="new_name")
```
