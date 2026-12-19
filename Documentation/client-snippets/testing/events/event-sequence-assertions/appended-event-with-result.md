```python
from uuid import uuid4

from cratis_chronicle import EventStore


# Register AuthorRegistered in the fresh test event store first.
async def test_append_result_and_stored_event(store: EventStore) -> None:
    author_id = uuid4()
    result = await store.event_log.append(author_id, AuthorRegistered("Jane Smith"))

    assert result.is_success
    # Read back the stored event using the sequence number from this append result.
    events = await store.event_log.get_from(result.sequence_number, event_source_id=author_id)
    assert events and events[0].context.sequence_number == result.sequence_number
    appended = events[0]
    assert appended.context.event_source_id == str(author_id)
    assert isinstance(appended.content, AuthorRegistered)
    assert appended.content.name == "Jane Smith"
```
