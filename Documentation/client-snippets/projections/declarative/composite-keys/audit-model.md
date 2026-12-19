```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class AuditEntryKey:
    user_id: str
    timestamp: datetime


@dataclass
class AuditEntryWithCompositeKey:
    id: AuditEntryKey
    action: str = ""
    details: str = ""
```
