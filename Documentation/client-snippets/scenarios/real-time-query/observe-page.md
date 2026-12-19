```python
from collections.abc import Callable

from cratis_chronicle import EventStore


async def observe_book_page(store: EventStore, update_view: Callable[[list[ScenariosQueryBook]], None]) -> None:
    # Python has no live page-size option; take the first 50 items from each snapshot locally.
    async with store.read_models.observe(ScenariosQueryBook) as updates:
        async for books in updates:
            update_view(books[:50])
```
