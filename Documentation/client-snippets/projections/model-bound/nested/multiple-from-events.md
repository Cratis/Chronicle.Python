```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedMultipleFrom:
    name: str
    schema: str


@event_type
@dataclass
class CommandRenamedForNestedMultipleFrom:
    name: str


@event_type
@dataclass
class CommandSchemaUpdatedForNestedMultipleFrom:
    schema: str


@event_type
@dataclass
class CommandClearedForNestedMultipleFrom:
    pass


@dataclass
class CommandItemNestedMultipleFrom:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommandMultipleFrom:
    command: CommandItemNestedMultipleFrom | None = None


# Python explicitly maps nested paths from each relevant event on the parent projection.
@projection(SliceWithNestedCommandMultipleFrom)
class SliceWithNestedCommandMultipleFromProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(CommandSetForNestedMultipleFrom)
            .set("command.name", from_="name")
            .set("command.schema", from_="schema")
        )
        builder.from_(CommandRenamedForNestedMultipleFrom).set("command.name", from_="name")
        builder.from_(CommandSchemaUpdatedForNestedMultipleFrom).set("command.schema", from_="schema")
        builder.from_(CommandClearedForNestedMultipleFrom).set_value("command", None)
```
