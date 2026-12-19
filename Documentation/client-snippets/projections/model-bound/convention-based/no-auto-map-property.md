```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, from_event, not_projected, set_from


@event_type
@dataclass
class NoAutoMapWorkArrangementSet:
    location: str
    work_mode: int


@event_type
@dataclass
class NoAutoMapCandidateSubmitted:
    name: str
    location: str


@from_event(NoAutoMapWorkArrangementSet)
@dataclass
class NoAutoMapAssignmentSummary:
    id: str = ""
    # location is sourced only from NoAutoMapWorkArrangementSet. NoAutoMapCandidateSubmitted is
    # value-mapped (for candidate_name) and also carries a location; not_projected stops that location
    # from being auto-mapped over the explicit value, while every other property keeps mapping.
    location: Annotated[str, set_from(NoAutoMapWorkArrangementSet, "location"), not_projected] = ""
    candidate_name: Annotated[str, set_from(NoAutoMapCandidateSubmitted, "name")] = ""
```
