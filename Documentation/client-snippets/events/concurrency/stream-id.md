```python
from dataclasses import dataclass
from datetime import date

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyMonthlyReportGenerated:
    month: str


async def generate_monthly_report(store: EventStore, account_id: str, month: date) -> None:
    month_key = month.strftime("%Y-%m")

    concurrency_scope = ConcurrencyScope(
        sequence_number=5,
        event_stream_type="Reporting",
        event_stream_id=month_key,
    )

    await store.event_log.append(
        account_id,
        ConcurrencyMonthlyReportGenerated(month_key),
        event_stream_type="Reporting",
        event_stream_id=month_key,
        concurrency_scope=concurrency_scope,
    )
```
