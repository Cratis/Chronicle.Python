```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecConstantKeyUserJoined:
    user_id: str
    user_name: str


@dataclass
class DecConstantKeyTeamMember:
    user_id: str = ""
    name: str = ""


@dataclass
class DecConstantKeyTeam:
    members: list[DecConstantKeyTeamMember] = field(default_factory=list)


@projection(DecConstantKeyTeam)
class DecConstantKeyTeamActivityProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        members = builder.children("members", identified_by="user_id")
        members.from_(DecConstantKeyUserJoined, parent_key="$value(main-team)").set("name", from_="user_name")
```
