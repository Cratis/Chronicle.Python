```python
from cratis_chronicle import EventStore


async def books_on_loan(store: EventStore) -> list[Book]:
    books = await store.read_models.get_all_instances(Book)
    return [book for book in books if book.on_loan]
```
