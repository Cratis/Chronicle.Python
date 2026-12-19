```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(SliceWithNestedCommand)
class SliceProjectionForNestedBasic:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(SliceCreatedForNestedEvents).set("name")

        # Python maps nested fields with dotted paths and clears the object with None.
        builder.from_(CommandSetForNestedEvents).set("command.name", from_="name").set(
            "command.schema", from_="schema"
        )
        builder.from_(CommandClearedForNestedEvents).set_value("command", None)
```
