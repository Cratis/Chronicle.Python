```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AutoMapAccountOpened:
    name: str
    email: str


@event_type
@dataclass
class AutoMapAccountEmailChanged:
    email: str


@dataclass
class AutoMapAccount:
    name: str = ""
    email: str = ""
    status: str = ""
    created_at: datetime | None = None


@projection(AutoMapAccount)
class AutoMapAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(AutoMapAccountOpened).set_value("status", "Active").set("created_at", from_context="occurred")
        builder.from_(AutoMapAccountEmailChanged)
```
