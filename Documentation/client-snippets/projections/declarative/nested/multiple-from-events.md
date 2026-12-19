```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandRenamedForNestedUpdates:
    new_name: str


@event_type
@dataclass
class CommandSchemaUpdatedForNestedUpdates:
    updated_schema: str


@projection(SliceWithNestedCommand)
class SliceProjectionForNestedUpdates:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(SliceCreatedForNestedEvents).set("name")

        # Python maps each event to the nested fields it changes.
        builder.from_(CommandSetForNestedEvents).set("command.name", from_="name").set(
            "command.schema", from_="schema"
        )
        builder.from_(CommandRenamedForNestedUpdates).set("command.name", from_="new_name")
        builder.from_(CommandSchemaUpdatedForNestedUpdates).set("command.schema", from_="updated_schema")
        builder.from_(CommandClearedForNestedEvents).set_value("command", None)
```
