```python
from dataclasses import dataclass

from cratis_chronicle import AppendResult, EventContext, EventSequence, event_type, reactor, tag


@event_type
@tag("customer-lifecycle")
@dataclass
class FilterByTagCustomerRegistered:
    email_address: str


async def register_vip(log: EventSequence, customer_id: str, email_address: str) -> AppendResult:
    return await log.append(customer_id, FilterByTagCustomerRegistered(email_address), tags=["vip", "onboarding"])


@reactor
class VipWelcomeReactor:
    async def registered(self, event: FilterByTagCustomerRegistered, context: EventContext) -> None:
        # Python checks tags in the handler, not at delivery.
        if "vip" not in context.tags:
            return
        print("VIP customer registration received")
```
