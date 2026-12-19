```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection, tag


@event_type
@dataclass
class TaggingSaleRecorded:
    product_id: str
    amount: Decimal


@dataclass
class TaggingSalesReport:
    product_id: str = ""
    total_sales: Decimal = Decimal("0")


@tag("Analytics", "Reporting", "Dashboard")
@projection(TaggingSalesReport)
class TaggingSalesReportProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TaggingSaleRecorded).add("total_sales", from_="amount")
```
