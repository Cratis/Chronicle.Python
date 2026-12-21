```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection, tag


@event_type
@dataclass
class TaggingKpiRecorded:
    kpi: str
    value: Decimal


@dataclass
class TaggingExecutiveDashboard:
    kpi: str = ""
    value: Decimal = Decimal("0")


@tag("Analytics", "Reporting")
@tag("Executive")
@projection(TaggingExecutiveDashboard)
class TaggingExecutiveDashboardProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TaggingKpiRecorded)
```
