```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import Artifacts, ChronicleClient, event_type, reactor


@event_type
@dataclass
class InvoiceIssued:
    customer: str
    amount: Decimal


@reactor(id="invoice-log", replayable=False)
class InvoiceLog:
    def issued(self, event: InvoiceIssued) -> None:
        print(f"Issued to {event.customer}")


artifacts = Artifacts.of([InvoiceIssued, InvoiceLog])
async with ChronicleClient("chronicle://localhost:35000", artifacts=artifacts) as client:
    store = await client.get_event_store("invoicing")
```
