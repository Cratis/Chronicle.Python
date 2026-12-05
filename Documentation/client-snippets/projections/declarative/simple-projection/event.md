```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class DecSimpleUserCreated:
    name: str
    email: str
    created_at: datetime
```
