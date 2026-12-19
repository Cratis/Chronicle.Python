```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class CustomerRegistered:
    email_address: str


async def register_customer(store: EventStore, email_address: str) -> None:
    result = await store.event_log.append(uuid4(), CustomerRegistered(email_address), event_source_type="customer")
    result.raise_if_failed()


@reactor
class CustomerWelcomeReactor:
    def registered(self, event: CustomerRegistered, context: EventContext) -> None:
        # Python receives all CustomerRegistered events; this check limits the work, not delivery.
        if context.event_source_type == "customer":
            self._send_welcome(event.email_address)

    def _send_welcome(self, email_address: str) -> None: ...
```
