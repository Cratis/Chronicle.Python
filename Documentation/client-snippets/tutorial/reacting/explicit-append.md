```python
from cratis_chronicle import EventContext, EventStore, reactor


class NotificationWasNotRecorded(Exception):
    def __init__(self, book_id: str) -> None:
        super().__init__(f"Notification for book {book_id} was not recorded")


@reactor
class WaitlistNotifierExplicitAppend:
    def __init__(self, store: EventStore, notifications: NotificationService) -> None:
        self._store = store
        self._notifications = notifications

    async def book_returned(self, event: BookReturned, context: EventContext) -> None:
        await self._notifications.notify_next_in_line(context.event_source_id)

        result = await self._store.event_log.append(context.event_source_id, WaitlistNotificationSent())
        if not result.is_success:
            raise NotificationWasNotRecorded(context.event_source_id)
```
