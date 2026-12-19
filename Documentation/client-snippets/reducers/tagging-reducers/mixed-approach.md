```python
from dataclasses import dataclass

from cratis_chronicle import event_type, reducer, tag


@event_type
@dataclass
class MetricRecorded:
    value: int


@dataclass
class ExecutiveDashboard:
    metric_count: int


@tag("Analytics", "Reporting")
@tag("Executive")
@reducer(ExecutiveDashboard)
class ExecutiveDashboardReducer:
    def recorded(self, event: MetricRecorded, current: ExecutiveDashboard | None) -> ExecutiveDashboard:
        return ExecutiveDashboard((current.metric_count if current else 0) + 1)
```
