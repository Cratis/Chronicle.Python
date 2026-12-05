```python
from datetime import datetime, timezone

from cratis_chronicle import EventStore


async def record_login(store: EventStore, event_source_id: str) -> None:
    # The Python client has no static tags on event types: the event carries exactly the tags given here.
    await store.event_log.append(
        event_source_id,
        TaggingUserLoggedIn("user123", datetime.now(timezone.utc)),
        tags=["production", "critical"],
    )
```
