```python
from dataclasses import dataclass

from cratis_chronicle import event_type, reducer, tag


@event_type
@dataclass
class ComplianceReviewed:
    status: str


@dataclass
class ComplianceReport:
    status: str


@tag("Analytics")
@tag("Compliance")
@tag("Auditing")
@reducer(ComplianceReport)
class ComplianceReportReducer:
    def reviewed(self, event: ComplianceReviewed, current: ComplianceReport | None) -> ComplianceReport:
        return ComplianceReport(event.status)
```
