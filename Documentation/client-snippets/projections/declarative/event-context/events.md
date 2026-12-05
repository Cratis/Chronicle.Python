```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class DecEventContextUserLoggedIn:
    username: str


@event_type
@dataclass
class DecEventContextUserPerformedAction:
    user_id: str
    action_type: str
```
