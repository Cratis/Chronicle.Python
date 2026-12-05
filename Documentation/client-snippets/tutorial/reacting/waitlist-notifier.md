```python
from typing import Protocol

from cratis_chronicle import EventContext, reactor


class NotificationService(Protocol):
    async def notify_next_in_line(self, book_id: str, book_title: str | None = None) -> None: ...


@reactor
class WaitlistNotifier:
    # Reactors are created without arguments unless you pass
    # Artifacts.discover(..., instance_factory=...) to create them with their dependencies.
    def __init__(self, notifications: NotificationService) -> None:
        self._notifications = notifications

    async def book_returned(self, event: BookReturned, context: EventContext) -> None:
        # context.event_source_id is the book id this happened to
        await self._notifications.notify_next_in_line(context.event_source_id)
```
