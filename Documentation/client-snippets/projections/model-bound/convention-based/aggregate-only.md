```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import count, event_type, from_event, set_from


@event_type
@dataclass
class AggOnlyArrangementSet:
    location: str


@event_type
@dataclass
class AggOnlyCandidateSubmitted:
    name: str
    location: str


@from_event(AggOnlyArrangementSet)
@dataclass
class AggOnlyAssignmentSummary:
    id: str = ""
    # AggOnlyCandidateSubmitted is subscribed only to be counted, so its identically named
    # location is not auto-mapped over the value sourced from AggOnlyArrangementSet.
    location: Annotated[str, set_from(AggOnlyArrangementSet, "location")] = ""
    candidate_count: Annotated[int, count(AggOnlyCandidateSubmitted)] = 0
```
