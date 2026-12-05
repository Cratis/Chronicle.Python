```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DecSimpleUser:
    name: str = ""
    email: str = ""
    created_at: datetime | None = None
```
