```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class DecNotRewindableUserAction:
    user_id: str
    action_type: str
    details: str


@event_type
@dataclass
class DecNotRewindableSystemEvent:
    component_name: str
    event_type: str
    data: str
```
