```python
from cratis_chronicle import EventContext, reducer


@reducer(ReadModel)
class SyncSignatures:
    # Without context
    def without_context(self, event: SomethingHappened, current: ReadModel | None) -> ReadModel | None: ...

    # With context
    def with_context(
        self, event: SomethingElseHappened, current: ReadModel | None, context: EventContext
    ) -> ReadModel | None: ...
```
