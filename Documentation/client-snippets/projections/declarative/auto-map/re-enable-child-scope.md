```python
from dataclasses import dataclass, field
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AutoMapTeamFormed:
    team_name: str


@event_type
@dataclass
class AutoMapMemberJoinedTeam:
    member_id: str
    display_name: str


@dataclass
class AutoMapTeamMember:
    member_id: str = ""
    display_name: str = ""


@dataclass
class AutoMapTeam:
    name: str = ""
    created_at: datetime | None = None
    members: list[AutoMapTeamMember] = field(default_factory=list)


@projection(AutoMapTeam)
class AutoMapTeamProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        builder.from_(AutoMapTeamFormed).set("name", from_="team_name").set("created_at", from_context="occurred")
        # A children scope has its own auto-map setting, which is on unless it calls no_auto_map().
        members = builder.children("members", identified_by="member_id")
        members.from_(AutoMapMemberJoinedTeam, key="member_id")
```
