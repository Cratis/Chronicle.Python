```python
from cratis_chronicle import EventContext, EventStore, reactor


@reactor
class WaitlistNotifierWithBookTitle:
    def __init__(self, store: EventStore, notifications: NotificationService) -> None:
        self._store = store
        self._notifications = notifications

    async def book_returned(self, event: BookReturned, context: EventContext) -> None:
        book = await self._store.read_models.get_instance_by_key(Book, context.event_source_id)
        await self._notifications.notify_next_in_line(context.event_source_id, book.title if book else None)
```
