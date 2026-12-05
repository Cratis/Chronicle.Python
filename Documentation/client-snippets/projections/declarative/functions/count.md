```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecFunctionsUserLoggedIn:
    username: str


@event_type
@dataclass
class DecFunctionsUserPerformedAction:
    username: str
    action_type: str


@dataclass
class DecFunctionsUserActivity:
    username: str = ""
    login_count: int = 0
    action_count: int = 0


@projection(DecFunctionsUserActivity)
class DecFunctionsUserActivityProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFunctionsUserLoggedIn).count("login_count")
        builder.from_(DecFunctionsUserPerformedAction).count("action_count")
```
