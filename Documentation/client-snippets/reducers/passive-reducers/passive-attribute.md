```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, read_model, reducer


@event_type
@dataclass
class TransactionCompleted:
    amount: Decimal


@read_model(passive=True)
@dataclass
class AdHocReport:
    total_revenue: Decimal
    transaction_count: int
    generated_at: datetime | None


@reducer(AdHocReport)
class AdHocReportReducer:
    def completed(
        self, event: TransactionCompleted, current: AdHocReport | None, context: EventContext
    ) -> AdHocReport:
        revenue = current.total_revenue if current else Decimal(0)
        count = current.transaction_count if current else 0
        return AdHocReport(revenue + event.amount, count + 1, context.occurred)
```
