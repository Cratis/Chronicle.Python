```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class UserCreatedDeclarativeEvery:
    name: str
    email: str


@event_type
@dataclass
class UserEmailChangedDeclarativeEvery:
    email: str


@dataclass
class UserProfileDeclarativeEvery:
    name: str = ""
    email: str = ""
    last_updated: datetime | None = None


@projection(UserProfileDeclarativeEvery)
class UserProfileDeclarativeEveryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Python declares the timestamp mapping explicitly on each handled event type.
        builder.from_(UserCreatedDeclarativeEvery).set("last_updated", from_context="occurred")
        builder.from_(UserEmailChangedDeclarativeEvery).set("last_updated", from_context="occurred")
```
