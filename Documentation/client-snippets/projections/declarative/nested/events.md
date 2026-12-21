```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class SliceCreatedForNestedEvents:
    name: str


@event_type
@dataclass
class CommandSetForNestedEvents:
    name: str
    schema: str


@event_type
@dataclass
class CommandClearedForNestedEvents:
    pass
```
