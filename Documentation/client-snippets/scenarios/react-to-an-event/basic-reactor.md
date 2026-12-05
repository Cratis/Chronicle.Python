```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class ScenariosReactBookReturned:
    isbn: str


@reactor
class ScenariosReactWaitlistNotifier:
    def __init__(self, notifications) -> None:
        self._notifications = notifications

    async def book_returned(self, event: ScenariosReactBookReturned, context: EventContext) -> None:
        # context.event_source_id is the source the event happened to (the book)
        await self._notifications.notify_next_in_line(context.event_source_id)
```
