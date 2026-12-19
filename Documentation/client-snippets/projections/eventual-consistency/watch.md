```python
import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from cratis_chronicle import EventStore, ProjectionBuilder, ReadModelChangeset, event_type, projection


@event_type
@dataclass
class EcWatchBookCreated:
    title: str
    author: str


@dataclass
class EcWatchBookInventory:
    id: str = ""
    title: str = ""
    author: str = ""


@projection(EcWatchBookInventory)
class EcWatchBookInventoryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(EcWatchBookCreated).set_from_event_source_id("id")


class EcWatchBookService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    def watch_book_changes(
        self,
    ) -> AbstractAsyncContextManager[AsyncIterator[ReadModelChangeset[EcWatchBookInventory]]]:
        return self._store.read_models.watch(EcWatchBookInventory)

    async def create_book_and_watch(self, title: str, author: str) -> None:
        book_id = str(uuid.uuid4())

        async def append_and_wait() -> None:
            # Enter the watch before appending so the kernel confirms the subscription first.
            async with self.watch_book_changes() as changes:
                result = await self._store.event_log.append(book_id, EcWatchBookCreated(title, author))
                result.raise_if_failed()
                async for change in changes:
                    if change.model_key == book_id and change.instance is not None:
                        print(f"Book projection updated: {change.instance.title}")
                        return
                raise RuntimeError("Book watch ended before the projection updated")

        await asyncio.wait_for(append_and_wait(), timeout=10)
```
