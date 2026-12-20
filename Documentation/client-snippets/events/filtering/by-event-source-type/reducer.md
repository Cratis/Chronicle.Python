```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reducer


@event_type
@dataclass
class FilterBySourceTypeInvoiceIssued:
    amount: Decimal


@dataclass
class CustomerInvoiceTotal:
    amount: Decimal


@reducer(CustomerInvoiceTotal)
class CustomerInvoiceTotalReducer:
    def issued(
        self, event: FilterBySourceTypeInvoiceIssued, current: CustomerInvoiceTotal | None, context: EventContext
    ) -> CustomerInvoiceTotal | None:
        # Python checks the source type in the handler, not at delivery.
        if context.event_source_type != "customer":
            return current
        return CustomerInvoiceTotal((current.amount if current else Decimal(0)) + event.amount)


async def issue_customer_invoice(log: EventSequence, customer_id: str, amount: Decimal) -> AppendResult:
    return await log.append(customer_id, FilterBySourceTypeInvoiceIssued(amount), event_source_type="customer")
```
