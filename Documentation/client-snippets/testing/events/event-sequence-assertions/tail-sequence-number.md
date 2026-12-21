```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class AuthorRegistered:
    name: str


@event_type
@dataclass
class BookAdded:
    title: str


# The store fixture supplies a fresh event log on a running Chronicle kernel.
async def test_event_log_tail(store: EventStore) -> None:
    await store.event_types.register(AuthorRegistered, BookAdded)
    author_id = uuid4()
    (await store.event_log.append(author_id, AuthorRegistered("Jane Smith"))).raise_if_failed()
    (await store.event_log.append(author_id, BookAdded("Clean Code"))).raise_if_failed()

    assert await store.event_log.get_tail_sequence_number() == 1
```
