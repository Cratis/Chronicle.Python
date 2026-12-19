```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ExplicitConventionUserRegistered:
    name: str
    email: str
    registered_at: datetime


@dataclass
class ExplicitConventionUser:
    id: str = ""
    name: str = ""
    email: str = ""
    registered_at: datetime | None = None


@projection(ExplicitConventionUser)
class ExplicitConventionProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        registration = builder.from_(ExplicitConventionUserRegistered)
        registration.set_from_event_source_id("id")
        registration.set("name").set("email").set("registered_at")
```
