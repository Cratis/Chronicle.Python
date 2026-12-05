```python
from cratis_chronicle import EventContext, reducer


@reducer(ReadModel)
class AsyncSignatures:
    # Without context
    async def without_context(self, event: SomethingHappened, current: ReadModel | None) -> ReadModel | None: ...

    # With context
    async def with_context(
        self, event: SomethingElseHappened, current: ReadModel | None, context: EventContext
    ) -> ReadModel | None: ...
```
