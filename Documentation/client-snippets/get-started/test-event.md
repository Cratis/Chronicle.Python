```python title="The event - an immutable fact"
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class TestEvent:
    message: str
```
