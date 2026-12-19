```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedClear:
    name: str
    schema: str


@event_type
@dataclass
class CommandClearedForNestedClear:
    pass


@dataclass
class CommandItemNestedClear:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommandClear:
    command: CommandItemNestedClear | None = None


# Python clears the parent property with a None mapping instead of annotating the nested type.
@projection(SliceWithNestedCommandClear)
class SliceWithNestedCommandClearProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CommandSetForNestedClear).set("command.name", from_="name").set("command.schema", from_="schema")
        builder.from_(CommandClearedForNestedClear).set_value("command", None)
```
