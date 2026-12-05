```python
from cratis_chronicle import reducer


@reducer(ReadModel)
class BasicSyncPattern:
    # Process event and return new state
    def process(self, event: SomethingHappened, current: ReadModel | None) -> ReadModel | None: ...
```
