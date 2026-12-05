```python
from cratis_chronicle import EventContext, EventStore, reactor


class ScenariosReactStockCouldNotBeDecreased(Exception):
    pass


@reactor
class ScenariosReactStockKeepingExplicit:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def book_reserved(self, event: ScenariosReactBookReserved, context: EventContext) -> None:
        result = await self._store.event_log.append(
            context.event_source_id, ScenariosReactStockDecreased(event.isbn, 1)
        )
        if not result.is_success:
            raise ScenariosReactStockCouldNotBeDecreased(f"Stock could not be decreased for ISBN {event.isbn}")
```
