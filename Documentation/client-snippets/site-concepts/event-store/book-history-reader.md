```python
from cratis_chronicle import AppendedEvent, EventStore


class BookHistoryReader:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def get_borrowings(self, book_id: str) -> list[AppendedEvent]:
        return await self._store.event_log.get_for_event_source_id(book_id, event_types=[BookBorrowed])
```
