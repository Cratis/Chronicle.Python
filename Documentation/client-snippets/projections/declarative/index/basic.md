```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecIndexUserRegistered:
    name: str
    email: str
    registered_at: datetime


@dataclass
class DecIndexUserProfile:
    name: str = ""
    email: str = ""
    registered_at: datetime | None = None


@projection(DecIndexUserProfile)
class DecIndexUserProfileProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecIndexUserRegistered)
```
