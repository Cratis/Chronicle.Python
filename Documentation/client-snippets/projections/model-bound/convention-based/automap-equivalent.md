```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ConventionEquivalentUserRegistered:
    name: str
    email: str


@dataclass
class ConventionEquivalentUser:
    name: str = ""
    email: str = ""


# Use a separate projection in Python. Auto-map is enabled by default.
@projection(ConventionEquivalentUser)
class ConventionEquivalentProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ConventionEquivalentUserRegistered)
```
