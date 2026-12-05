```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class BookAdded:
    title: str
    isbn: str
```
