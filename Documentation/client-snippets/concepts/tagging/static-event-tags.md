```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type, tag


@event_type
@tag("analytics", "user-action")
@dataclass
class TaggingUserLoggedIn:
    user_id: str
    logged_in_at: datetime


@event_type
@tag("security")
@tag("audit")
@dataclass
class TaggingUserPasswordChanged:
    user_id: str
    changed_at: datetime
```
