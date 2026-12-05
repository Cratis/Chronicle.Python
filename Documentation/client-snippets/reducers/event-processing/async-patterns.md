```python
from cratis_chronicle import EventContext, reducer


@reducer(ReadModel)
class AsyncPatterns:
    # Async without context
    async def process(self, event: SomethingHappened, current: ReadModel | None) -> ReadModel | None: ...

    # Async with context
    async def process_with_context(
        self, event: SomethingElseHappened, current: ReadModel | None, context: EventContext
    ) -> ReadModel | None: ...
```
