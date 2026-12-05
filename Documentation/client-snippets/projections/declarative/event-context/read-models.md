```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DecEventContextUserActivity:
    user_id: str = ""
    last_login: datetime | None = None
    last_activity: datetime | None = None


@dataclass
class DecEventContextAuditEntry:
    event_id: int = 0
    occurred_at: datetime | None = None
    correlation_id: str = ""
    action_type: str = ""
    user_id: str = ""
```
