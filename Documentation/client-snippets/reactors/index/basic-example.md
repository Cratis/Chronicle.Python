```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class EmailConfirmed:
    email: str


@reactor
class EmailNotificationsReactor:
    async def confirmed(self, event: EmailConfirmed, context: EventContext) -> None:
        await self._send_confirmation(event.email, context.occurred)

    async def _send_confirmation(self, email: str, occurred: datetime | None) -> None: ...
```
