```python
from dataclasses import dataclass
from datetime import date

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class BookBorrowed:
    member: str
    due_date: date


class LendingService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def lend(self, book_id: str, member: str, due_date: date) -> None:
        result = await self._store.event_log.append(book_id, BookBorrowed(member, due_date))
        result.raise_if_failed()
```
