```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, read_model, reducer


@event_type
@dataclass
class PaymentReceived:
    category: str
    amount: Decimal


@read_model(passive=True)
@dataclass
class MonthlyRevenueReport:
    total_revenue: Decimal
    revenue_by_category: dict[str, Decimal]
    month: int | None
    year: int | None


@reducer(MonthlyRevenueReport)
class MonthlyRevenueReportReducer:
    def received(
        self, event: PaymentReceived, current: MonthlyRevenueReport | None, context: EventContext
    ) -> MonthlyRevenueReport:
        total_revenue = current.total_revenue if current else Decimal(0)
        by_category = dict(current.revenue_by_category) if current else {}
        by_category[event.category] = by_category.get(event.category, Decimal(0)) + event.amount
        occurred = context.occurred
        return MonthlyRevenueReport(
            total_revenue + event.amount,
            by_category,
            occurred.month if occurred is not None else None,
            occurred.year if occurred is not None else None,
        )
```
