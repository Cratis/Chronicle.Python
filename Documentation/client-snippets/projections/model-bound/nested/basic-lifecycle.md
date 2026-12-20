```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedBasic:
    name: str
    schema: str


@event_type
@dataclass
class CommandClearedForNestedBasic:
    pass


@dataclass
class CommandItemNestedBasic:
    name: str = ""
    schema: str = ""


@dataclass
class SliceWithNestedCommandBasic:
    id: str = ""
    name: str = ""
    command: CommandItemNestedBasic | None = None


# Python maps the nested properties from the parent projection.
@projection(SliceWithNestedCommandBasic)
class SliceWithNestedCommandBasicProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(CommandSetForNestedBasic)
            .set("name")
            .set("command.name", from_="name")
            .set("command.schema", from_="schema")
        )
        builder.from_(CommandClearedForNestedBasic).set_value("command", None)
```
