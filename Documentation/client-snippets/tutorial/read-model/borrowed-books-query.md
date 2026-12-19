```python
from cratis_chronicle import EventStore


async def borrowed_books(store: EventStore) -> list[BorrowedBook]:
    return await store.read_models.get_all_instances(BorrowedBook)
```
