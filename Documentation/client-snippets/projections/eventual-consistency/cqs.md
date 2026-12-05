```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class EcCqsBookCreated:
    title: str


@dataclass
class EcCqsBook:
    id: str = ""
    title: str = ""


# Commands: fire and forget, never return projected state
class EcCqsBookCommandHandler:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def create(self, book_id: str, title: str) -> None:
        result = await self._store.event_log.append(book_id, EcCqsBookCreated(title))
        result.raise_if_failed()


# Queries: always read from projections
class EcCqsBookQueryHandler:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def get_book(self, book_id: str) -> EcCqsBook | None:
        return await self._store.read_models.get_instance_by_key(EcCqsBook, book_id)
```
