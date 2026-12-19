```python
from dataclasses import dataclass
from typing import Protocol

from cratis_chronicle import EventContext, event_type, reactor, tag


@event_type
@dataclass
class TaggingReactorsCustomerRegistered:
    email: str
    name: str


class TaggingReactorsWelcomeEmailService(Protocol):
    async def send_welcome_email(self, email: str, name: str) -> None: ...


@tag("Notifications", "Customer", "Email")
@reactor
class TaggingReactorsCustomerNotificationReactor:
    def __init__(self, service: TaggingReactorsWelcomeEmailService) -> None:
        self._service = service

    async def registered(self, event: TaggingReactorsCustomerRegistered, context: EventContext) -> None:
        await self._service.send_welcome_email(event.email, event.name)
```
