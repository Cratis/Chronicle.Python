```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventSequence, event_type


@event_type
@dataclass
class InvoiceLineAdded:
    description: str
    amount: Decimal


async def try_append_line(event_log: EventSequence, invoice_id: str) -> bool:
    result = await event_log.append(
        invoice_id,
        InvoiceLineAdded("Consulting", Decimal("500")),
        event_stream_type="invoices",
        event_stream_id="invoice-42",
    )
    if any(violation.constraint_name == "closed-stream" for violation in result.constraint_violations):
        return False
    result.raise_if_failed()
    return True
```
