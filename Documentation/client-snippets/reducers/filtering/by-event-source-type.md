```python
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reducer


@event_type
@dataclass
class InvoiceIssued:
    amount: Decimal


@dataclass
class CustomerInvoiceTotal:
    amount: Decimal


async def issue_customer_invoice(store: EventStore, amount: Decimal) -> None:
    result = await store.event_log.append(uuid4(), InvoiceIssued(amount), event_source_type="customer")
    result.raise_if_failed()


@reducer(CustomerInvoiceTotal)
class CustomerInvoiceTotalReducer:
    def issued(
        self, event: InvoiceIssued, current: CustomerInvoiceTotal | None, context: EventContext
    ) -> CustomerInvoiceTotal | None:
        # Python receives nonmatching events too; leave the state unchanged for those events.
        if context.event_source_type != "customer":
            return current
        amount = current.amount if current else Decimal(0)
        return CustomerInvoiceTotal(amount + event.amount)
```
