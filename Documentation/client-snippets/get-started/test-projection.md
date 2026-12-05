```python title="The projection - builds queryable state"
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class TestProjection:
    message: str = ""
    event_source: str = ""


@projection(TestProjection)
class TestProjectionDefinition:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TestEvent).set("message").set_from_event_source_id("event_source")
```
