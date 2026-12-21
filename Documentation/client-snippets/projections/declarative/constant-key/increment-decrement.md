```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecConstantKeyUserRegistered:
    name: str


@event_type
@dataclass
class DecConstantKeyUserLoggedIn:
    pass


@event_type
@dataclass
class DecConstantKeyUserLoggedOut:
    pass


@dataclass
class DecConstantKeySiteStatistics:
    total_users: int = 0
    active_sessions: int = 0


@projection(DecConstantKeySiteStatistics)
class DecConstantKeySiteStatisticsProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        site_key = "$value(site)"
        builder.from_(DecConstantKeyUserRegistered, key=site_key).count("total_users")
        builder.from_(DecConstantKeyUserLoggedIn, key=site_key).increment("active_sessions")
        builder.from_(DecConstantKeyUserLoggedOut, key=site_key).decrement("active_sessions")
```
