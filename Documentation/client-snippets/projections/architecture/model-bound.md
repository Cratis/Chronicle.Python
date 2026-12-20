```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import count as count_events
from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class ArchitectureModelBoundItemAdded:
    category: str


@from_event(ArchitectureModelBoundItemAdded, key="category")
@dataclass
class ArchitectureModelBoundSummary:
    category: str = ""
    count: Annotated[int, count_events(ArchitectureModelBoundItemAdded)] = 0
```
