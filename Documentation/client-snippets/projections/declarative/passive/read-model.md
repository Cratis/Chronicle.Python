```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DecPassiveUserSummary:
    name: str = ""
    email: str = ""
    login_count: int = 0
    last_login_at: datetime | None = None
```
