```python
from cratis_chronicle import EventContext, reducer


@reducer(ReadModel)
class PatternWithContext:
    # Access occurred time, correlation id, etc.
    def process(
        self, event: SomethingHappened, current: ReadModel | None, context: EventContext
    ) -> ReadModel | None: ...
```
