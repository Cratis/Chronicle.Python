```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, EventStore, read_model, reactor


@read_model
@dataclass
class ScenariosReactBook:
    title: str = ""


@reactor
class ScenariosReactWaitlistNotifierWithTitle:
    def __init__(self, store: EventStore, notifications) -> None:
        self._store = store
        self._notifications = notifications

    async def book_returned(self, event: ScenariosReactBookReturned, context: EventContext) -> None:
        book = await self._store.read_models.get_instance_by_key(ScenariosReactBook, context.event_source_id)
        if book is None:
            raise LookupError(f"Book {context.event_source_id} is not available yet")
        await self._notifications.notify_next_in_line(context.event_source_id, book.title)
```
