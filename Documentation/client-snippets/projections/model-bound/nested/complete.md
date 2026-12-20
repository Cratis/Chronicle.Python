```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class SliceCreatedForNestedComplete:
    name: str


@event_type
@dataclass
class CommandSetForNestedComplete:
    command_id: str
    name: str
    schema: str
    rules: str
    state_schema: str


@event_type
@dataclass
class CommandRenamedForNestedComplete:
    command_id: str
    name: str


@event_type
@dataclass
class CommandDefinitionUpdatedForNestedComplete:
    command_id: str
    schema: str
    rules: str
    state_schema: str


@event_type
@dataclass
class CommandClearedForNestedComplete:
    pass


@dataclass
class CommandItemNestedComplete:
    id: str = ""
    name: str = ""
    schema: str = ""
    rules: str = ""
    state_schema: str = ""


@dataclass
class SliceNestedComplete:
    id: str = ""
    name: str = ""
    command: CommandItemNestedComplete | None = None


# Python declares the command mappings as property paths on the parent projection.
@projection(SliceNestedComplete)
class SliceNestedCompleteProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(SliceCreatedForNestedComplete).set("name")
        (
            builder.from_(CommandSetForNestedComplete)
            .set("command.id", from_="command_id")
            .set("command.name", from_="name")
            .set("command.schema", from_="schema")
            .set("command.rules", from_="rules")
            .set("command.state_schema", from_="state_schema")
        )
        builder.from_(CommandRenamedForNestedComplete).set("command.name", from_="name")
        (
            builder.from_(CommandDefinitionUpdatedForNestedComplete)
            .set("command.schema", from_="schema")
            .set("command.rules", from_="rules")
            .set("command.state_schema", from_="state_schema")
        )
        builder.from_(CommandClearedForNestedComplete).set_value("command", None)
```
