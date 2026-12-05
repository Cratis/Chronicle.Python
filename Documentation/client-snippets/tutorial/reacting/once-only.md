```python
from cratis_chronicle import EventContext, reactor


# replayable=False keeps the whole reactor out of replays; it does not prevent ordinary retries.
@reactor(replayable=False)
class WaitlistNotifierOnceOnly:
    def __init__(self, notifications: NotificationService) -> None:
        self._notifications = notifications

    async def book_returned(self, event: BookReturned, context: EventContext) -> None:
        await self._notifications.notify_next_in_line(context.event_source_id)
```
