```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, read_model


@read_model
@dataclass
class ScenariosQueryBook:
    title: str = ""
    on_loan: bool = False


class ScenariosQueryBookService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def get_book(self, book_id: str) -> ScenariosQueryBook | None:
        return await self._store.read_models.get_instance_by_key(ScenariosQueryBook, book_id)
```
