```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, from_event, projection


@event_type
@dataclass
class ConventionEquivalentUserRegistered:
    name: str
    email: str


@from_event(ConventionEquivalentUserRegistered)
@dataclass
class ConventionEquivalentUser:
    id: str = ""
    name: str = ""
    email: str = ""


@dataclass
class ConventionEquivalentDeclarativeUser:
    id: str = ""
    name: str = ""
    email: str = ""


@projection(ConventionEquivalentDeclarativeUser)
class ConventionEquivalentProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ConventionEquivalentUserRegistered)
```
