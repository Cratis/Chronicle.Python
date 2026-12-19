```python
from cratis_chronicle import EventStore


async def get_book_page(store: EventStore) -> list[GetStartedBook]:
    return await store.read_models.get_instances(GetStartedBook, skip=0, take=20)
```
