```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection, tag


@event_type
@dataclass
class TaggingAuditEntryRecorded:
    entry_id: str
    category: str


@dataclass
class TaggingComplianceReport:
    entry_id: str = ""
    category: str = ""


@tag("Analytics")
@tag("Compliance")
@tag("Auditing")
@projection(TaggingComplianceReport)
class TaggingComplianceReportProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TaggingAuditEntryRecorded)
```
