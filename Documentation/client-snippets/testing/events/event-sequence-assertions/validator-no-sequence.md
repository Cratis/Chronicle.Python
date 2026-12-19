```python
from cratis_chronicle import EventSequence


async def assert_first_author_name(event_log: EventSequence) -> None:
    events = await event_log.get_from(event_types=(AuthorRegistered,))
    assert events
    author = events[0].content
    assert isinstance(author, AuthorRegistered)
    assert author.name == "Jane Smith"
```
