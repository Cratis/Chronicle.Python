```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedMultipleClear:
    name: str
    schema: str


@event_type
@dataclass
class CommandClearedForNestedMultipleClear:
    pass


@event_type
@dataclass
class SliceArchivedForNestedMultipleClear:
    pass


@dataclass
class CommandItemNestedMultipleClear:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommandMultipleClear:
    command: CommandItemNestedMultipleClear | None = None


# Python clears the parent property with a fluent mapping for each event.
@projection(SliceWithNestedCommandMultipleClear)
class SliceWithNestedCommandMultipleClearProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(CommandSetForNestedMultipleClear)
            .set("command.name", from_="name")
            .set("command.schema", from_="schema")
        )
        builder.from_(CommandClearedForNestedMultipleClear).set_value("command", None)
        builder.from_(SliceArchivedForNestedMultipleClear).set_value("command", None)
```
