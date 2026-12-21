```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import count as count_events
from cratis_chronicle import event_type, from_event


@event_type
@dataclass
class InventoryItemAdded:
    category: str


@from_event(InventoryItemAdded, key="category")
@dataclass
class ArchitectureModelBoundSummary:
    category: str = ""
    count: Annotated[int, count_events(InventoryItemAdded)] = 0
```
