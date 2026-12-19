```python
from dataclasses import dataclass

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reactor


@event_type
@dataclass
class FilterBySourceTypeCustomerRegistered:
    email_address: str


async def register_customer(log: EventSequence, customer_id: str, email_address: str) -> AppendResult:
    return await log.append(
        customer_id, FilterBySourceTypeCustomerRegistered(email_address), event_source_type="customer"
    )


@reactor
class CustomerWelcomeReactor:
    async def registered(self, event: FilterBySourceTypeCustomerRegistered, context: EventContext) -> None:
        # Python checks the source type in the handler, not at delivery.
        if context.event_source_type != "customer":
            return
        print("Customer registration received")
```
