```python
from uuid import uuid4

from cratis_chronicle import EventStore


# Register AuthorRegistered in the fresh test event store first.
async def test_events_by_source(store: EventStore) -> None:
    author1, author2 = uuid4(), uuid4()
    (await store.event_log.append(author1, AuthorRegistered("Jane Smith"))).raise_if_failed()
    (await store.event_log.append(author2, AuthorRegistered("John Doe"))).raise_if_failed()

    first_author_events = await store.event_log.get_for_event_source_id(author1, event_types=(AuthorRegistered,))
    assert first_author_events and first_author_events[0].context.sequence_number == 0
    assert first_author_events[0].content.name == "Jane Smith"

    second_author_events = await store.event_log.get_for_event_source_id(author2, event_types=(AuthorRegistered,))
    assert second_author_events and second_author_events[0].content.name == "John Doe"
    assert any(event.content.name == "Jane Smith" for event in first_author_events)
```
