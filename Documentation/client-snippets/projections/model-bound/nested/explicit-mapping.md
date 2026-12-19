```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedExplicit:
    command_name: str
    json_schema: str


@event_type
@dataclass
class CommandSchemaUpdatedForNestedExplicit:
    updated_schema: str


@event_type
@dataclass
class CommandClearedForNestedExplicit:
    pass


@dataclass
class CommandItemNestedExplicit:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommandExplicit:
    command: CommandItemNestedExplicit | None = None


# Python maps differently named payload fields to paths on the parent projection.
@projection(SliceWithNestedCommandExplicit)
class SliceWithNestedCommandExplicitProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(CommandSetForNestedExplicit)
            .set("command.name", from_="command_name")
            .set("command.schema", from_="json_schema")
        )
        builder.from_(CommandSchemaUpdatedForNestedExplicit).set("command.schema", from_="updated_schema")
        builder.from_(CommandClearedForNestedExplicit).set_value("command", None)
```
