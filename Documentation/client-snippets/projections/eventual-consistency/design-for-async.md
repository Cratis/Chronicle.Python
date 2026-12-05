```python
import uuid
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class EcBookCreated:
    title: str
    author: str


@dataclass
class EcBookInventory:
    id: str = ""
    title: str = ""
    author: str = ""


class EcBookService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    # Good: fire and forget, don't wait for the projection before returning
    async def create_book(self, title: str, author: str) -> str:
        book_id = str(uuid.uuid4())
        (await self._store.event_log.append(book_id, EcBookCreated(title, author))).raise_if_failed()
        return book_id

    # Problematic: expecting immediate consistency
    async def create_book_and_return(self, title: str, author: str) -> EcBookInventory | None:
        book_id = str(uuid.uuid4())
        (await self._store.event_log.append(book_id, EcBookCreated(title, author))).raise_if_failed()

        # The projection may not have run yet, so this can return None
        return await self._store.read_models.get_instance_by_key(EcBookInventory, book_id)
```
