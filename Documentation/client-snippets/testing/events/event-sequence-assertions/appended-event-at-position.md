```python
from cratis_chronicle import EventSequence


# Use the log populated with the two events above.
async def assert_appended_event_positions(event_log: EventSequence) -> None:
    events = {event.context.sequence_number: event.content for event in await event_log.get_from(0)}
    assert isinstance(events.get(0), AuthorRegistered)
    assert isinstance(events.get(1), BookAdded)
```
