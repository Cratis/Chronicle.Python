```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class ChoosingStyleBookRegistered:
    title: str
    isbn: str


# The Python client cannot mark member_name as personal data yet.
@event_type
@dataclass
class ChoosingStyleBookBorrowed:
    member_name: str


@event_type
@dataclass
class ChoosingStyleBookReturned:
    pass
```
