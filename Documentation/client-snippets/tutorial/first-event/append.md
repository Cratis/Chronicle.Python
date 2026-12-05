```python
from cratis_chronicle import EventStore


async def add_book(store: EventStore) -> BookId:
    book = BookId.new()
    # The event log takes the event source id as a string or UUID: pass the value the concept wraps.
    result = await store.event_log.append(book.value, BookAdded("The Pragmatic Programmer", "978-0135957059"))
    result.raise_if_failed()
    return book
```
