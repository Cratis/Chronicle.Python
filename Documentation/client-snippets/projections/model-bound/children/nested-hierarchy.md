```python
from dataclasses import dataclass, field
from typing import Annotated

from cratis_chronicle import children_from, event_type, from_event, join


@event_type
@dataclass
class MbChildrenNestedOrganizationCreated:
    name: str


@event_type
@dataclass
class MbChildrenNestedDepartmentAdded:
    id: str
    name: str


@event_type
@dataclass
class MbChildrenNestedDepartmentRenamed:
    new_name: str


@event_type
@dataclass
class MbChildrenNestedTeamAdded:
    id: str
    department_id: str
    name: str


@event_type
@dataclass
class MbChildrenNestedTeamRenamed:
    new_name: str


@dataclass
class MbChildrenNestedTeam:
    id: str = ""
    name: Annotated[str, join(MbChildrenNestedTeamRenamed, on="id", property="new_name")] = ""


@dataclass
class MbChildrenNestedDepartment:
    id: str = ""
    name: Annotated[str, join(MbChildrenNestedDepartmentRenamed, on="id", property="new_name")] = ""
    teams: Annotated[
        list[MbChildrenNestedTeam],
        children_from(MbChildrenNestedTeamAdded, key="id", parent_key="department_id"),
    ] = field(default_factory=list)


@from_event(MbChildrenNestedOrganizationCreated)
@dataclass
class MbChildrenNestedOrganization:
    id: str = ""
    name: str = ""
    departments: Annotated[
        list[MbChildrenNestedDepartment],
        children_from(MbChildrenNestedDepartmentAdded, key="id"),
    ] = field(default_factory=list)
```
