```python
from uuid import uuid4

from cratis_chronicle import EventStore


# Register AuthorRegistered and BookAdded in the fresh test event store first.
async def test_appended_event_types(store: EventStore) -> None:
    author_id = uuid4()
    (await store.event_log.append(author_id, AuthorRegistered("Jane Smith"))).raise_if_failed()
    (await store.event_log.append(author_id, BookAdded("Clean Code"))).raise_if_failed()

    events = await store.event_log.get_for_event_source_id(author_id)
    assert any(isinstance(event.content, AuthorRegistered) for event in events)
    assert any(isinstance(event.content, BookAdded) for event in events)
```
