```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, reducer, tag


@event_type
@dataclass
class SaleRecorded:
    amount: Decimal


@dataclass
class SalesReport:
    total_sales: Decimal


@tag("Analytics", "Reporting", "Dashboard")
@reducer(SalesReport)
class SalesReportReducer:
    def recorded(self, event: SaleRecorded, current: SalesReport | None) -> SalesReport:
        total = current.total_sales if current else Decimal(0)
        return SalesReport(total + event.amount)
```
