```python
from dataclasses import dataclass
from typing import Protocol

from cratis_chronicle import EventContext, event_type, reactor, tag


@event_type
@dataclass
class TaggingReactorsOrderShipped:
    phone_number: str
    tracking_number: str


class TaggingReactorsSmsService(Protocol):
    async def send_shipping_notification(self, phone_number: str, tracking_number: str) -> None: ...


@tag("Notifications", "SMS")
@tag("Customer")
@reactor
class TaggingReactorsSmsNotificationReactor:
    def __init__(self, service: TaggingReactorsSmsService) -> None:
        self._service = service

    async def shipped(self, event: TaggingReactorsOrderShipped, context: EventContext) -> None:
        await self._service.send_shipping_notification(event.phone_number, event.tracking_number)
```
