```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ValidationConfiguredWithMultipleNested:
    rule_name: str


@event_type
@dataclass
class ValidationRemovedWithMultipleNested:
    pass


@dataclass
class ValidationConfigWithMultipleNested:
    rule_name: str = ""


@dataclass
class SliceWithMultipleNested:
    name: str = ""
    command: CommandItemForNestedCommand | None = None
    validation: ValidationConfigWithMultipleNested | None = None


@projection(SliceWithMultipleNested)
class SliceProjectionWithMultipleNested:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(SliceCreatedForNestedEvents).set("name")

        # Python uses distinct property paths to update and clear each optional object.
        builder.from_(CommandSetForNestedEvents).set("command.name", from_="name").set(
            "command.schema", from_="schema"
        )
        builder.from_(CommandClearedForNestedEvents).set_value("command", None)
        builder.from_(ValidationConfiguredWithMultipleNested).set("validation.rule_name", from_="rule_name")
        builder.from_(ValidationRemovedWithMultipleNested).set_value("validation", None)
```
