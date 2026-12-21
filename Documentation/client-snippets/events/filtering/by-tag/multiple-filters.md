```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class FilterByTagMultiCustomerRegistered:
    email_address: str


@reactor
class PriorityNotificationsReactor:
    async def registered(self, event: FilterByTagMultiCustomerRegistered, context: EventContext) -> None:
        # Python checks either tag in the handler, not at delivery.
        if "vip" not in context.tags and "priority" not in context.tags:
            return
        print("Priority customer registration received")
```
