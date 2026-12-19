```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection, tag


@dataclass
class FilteringOrderReport:
    customer_id: str = ""


# Labels the projection for discoverability; it does not filter events.
@tag("reporting")
@projection(FilteringOrderReport)
class FilteringOrderReportingProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(FilteringOrderPlaced, key="customer_id")
```
