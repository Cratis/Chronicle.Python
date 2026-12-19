```python
from uuid import uuid4

from cratis_chronicle import EventStore


# Register AuthorRegistered and UniqueAuthorName in the fresh test event store first.
async def test_registering_a_duplicate_author(store: EventStore) -> None:
    first = await store.event_log.append(uuid4(), AuthorRegistered("Jane Smith"))
    first.raise_if_failed()

    result = await store.event_log.append(uuid4(), AuthorRegistered("Jane Smith"))

    assert not result.is_success
```
