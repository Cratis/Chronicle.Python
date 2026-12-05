```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AutoMapUserCreated:
    name: str
    email: str


@event_type
@dataclass
class AutoMapUserRenamed:
    name: str


@dataclass
class AutoMapUser:
    name: str = ""
    email: str = ""


@projection(AutoMapUser)
class AutoMapUserProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(AutoMapUserCreated)
        builder.from_(AutoMapUserRenamed)
```
