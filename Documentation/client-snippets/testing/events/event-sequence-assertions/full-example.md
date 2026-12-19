```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class LibraryCreated:
    name: str


# The store fixture supplies a fresh event log on a running Chronicle kernel.
async def test_registering_an_author_and_adding_a_book(store: EventStore) -> None:
    await store.event_types.register(LibraryCreated, AuthorRegistered, BookAdded)
    author_id = uuid4()
    (await store.event_log.append(author_id, LibraryCreated("Main Library"))).raise_if_failed()
    (await store.event_log.append(author_id, AuthorRegistered("Jane Smith"))).raise_if_failed()
    (await store.event_log.append(author_id, BookAdded("Clean Code"))).raise_if_failed()

    assert await store.event_log.get_tail_sequence_number() == 2
    events = {event.context.sequence_number: event.content for event in await store.event_log.get_from(1)}
    author, book = events.get(1), events.get(2)
    assert isinstance(author, AuthorRegistered)
    assert author.name == "Jane Smith"
    assert isinstance(book, BookAdded)
    assert book.title == "Clean Code"
```
