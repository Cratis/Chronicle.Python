```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class EventsIndexEmployeeRegistered:
    first_name: str
    last_name: str
```
