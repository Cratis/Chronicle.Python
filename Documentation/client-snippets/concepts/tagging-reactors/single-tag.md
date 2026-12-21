```python
from dataclasses import dataclass
from typing import Protocol

from cratis_chronicle import EventContext, event_type, reactor, tag


@event_type
@dataclass
class TaggingReactorsOrderPlaced:
    customer_id: str
    order_id: str


class TaggingReactorsEmailService(Protocol):
    async def send_order_confirmation(self, customer_id: str, order_id: str) -> None: ...


@tag("Notifications")
@reactor
class TaggingReactorsOrderConfirmationReactor:
    def __init__(self, service: TaggingReactorsEmailService) -> None:
        self._service = service

    async def placed(self, event: TaggingReactorsOrderPlaced, context: EventContext) -> None:
        await self._service.send_order_confirmation(event.customer_id, event.order_id)
```
