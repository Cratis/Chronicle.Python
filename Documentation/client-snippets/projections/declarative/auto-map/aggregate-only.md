```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DeclAggArrangementSet:
    location: str


@event_type
@dataclass
class DeclAggCandidateSubmitted:
    name: str
    location: str


@dataclass
class DeclAggAssignmentSummary:
    location: str = ""
    candidate_count: int = 0


@projection(DeclAggAssignmentSummary)
class DeclAggAssignmentProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DeclAggArrangementSet)
        builder.from_(DeclAggCandidateSubmitted).count("candidate_count")
```
