```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DecNotRewindableAuditLogEntry:
    user_id: str = ""
    action: str = ""
    details: str = ""
    occurred_at: datetime | None = None
    processed_at: datetime | None = None
    sequence_number: int = 0
```
