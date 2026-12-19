```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reducer, tag


@event_type
@dataclass
class DashboardCreated:
    name: str


@dataclass
class Dashboard:
    id: str
    name: str


@tag("Sales", "Inventory", "Customer")  # Domain
@tag("Analytics", "Reporting", "Dashboard", "Auditing")  # Purpose
@tag("Executive", "Operations", "Finance")  # Stakeholder
@tag("Aggregates", "Summaries", "Metrics")  # Data type
@reducer(Dashboard)
class DashboardReducer:
    def created(self, event: DashboardCreated, current: Dashboard | None, context: EventContext) -> Dashboard:
        return Dashboard(context.event_source_id, event.name)
```
