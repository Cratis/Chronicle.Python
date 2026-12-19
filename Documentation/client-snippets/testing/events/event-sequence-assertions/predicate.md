```python
from cratis_chronicle import EventSequence


async def assert_author_matching_name(event_log: EventSequence) -> None:
    events = await event_log.get_from(event_types=(AuthorRegistered,))
    assert any(event.content.name == "Jane Smith" for event in events)
    assert any(event.context.sequence_number == 0 and event.content.name == "Jane Smith" for event in events)
```
