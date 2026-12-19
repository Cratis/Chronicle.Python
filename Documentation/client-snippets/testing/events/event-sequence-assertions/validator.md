```python
from cratis_chronicle import EventSequence


async def assert_author_at_start(event_log: EventSequence) -> None:
    events = await event_log.get_from(0, event_types=(AuthorRegistered,))
    assert events and events[0].context.sequence_number == 0
    author = events[0].content
    assert isinstance(author, AuthorRegistered)
    assert author.name == "Jane Smith"
```
