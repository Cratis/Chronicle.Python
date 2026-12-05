```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class CamelCasingUserRegistered:
    first_name: str
    last_name: str
    email_address: str
    registration_date: datetime
```
