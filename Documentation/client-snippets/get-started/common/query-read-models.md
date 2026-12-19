```python
from cratis_chronicle import EventStore


async def query_books(store: EventStore) -> tuple[list[GetStartedBook], list[GetStartedBorrowedBook]]:
    books = await store.read_models.get_all_instances(GetStartedBook)
    borrowed_books = await store.read_models.get_all_instances(GetStartedBorrowedBook)
    return books, borrowed_books
```
