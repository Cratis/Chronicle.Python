```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CommandSetForNestedMultiple:
    name: str
    schema: str


@event_type
@dataclass
class CommandClearedForNestedMultiple:
    pass


@event_type
@dataclass
class ValidationConfiguredForNestedMultiple:
    rules: str
    is_strict: bool


@event_type
@dataclass
class ValidationRemovedForNestedMultiple:
    pass


@dataclass
class CommandItemNestedMultiple:
    name: str = ""
    schema: str = ""


@dataclass
class ValidationConfigNestedMultiple:
    rules: str = ""
    is_strict: bool = False


@dataclass
class SliceWithMultipleNestedObjects:
    name: str = ""
    command: CommandItemNestedMultiple | None = None
    validation: ValidationConfigNestedMultiple | None = None


# Python selects each nested object by property path rather than by declaring a scope.
@projection(SliceWithMultipleNestedObjects)
class SliceWithMultipleNestedObjectsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        (
            builder.from_(CommandSetForNestedMultiple)
            .set("command.name", from_="name")
            .set("command.schema", from_="schema")
        )
        builder.from_(CommandClearedForNestedMultiple).set_value("command", None)
        (
            builder.from_(ValidationConfiguredForNestedMultiple)
            .set("validation.rules", from_="rules")
            .set("validation.is_strict", from_="is_strict")
        )
        builder.from_(ValidationRemovedForNestedMultiple).set_value("validation", None)
```
