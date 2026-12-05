```python
import uuid

from cratis_chronicle import EventStore


async def add_book(store: EventStore) -> uuid.UUID:
    book_id = uuid.uuid4()
    result = await store.event_log.append(
        book_id, GetStartedBookAdded("The Pragmatic Programmer", "978-0135957059")
    )
    result.raise_if_failed()
    return book_id
```
