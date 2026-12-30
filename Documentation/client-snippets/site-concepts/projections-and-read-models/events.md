```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class BookRegistered:
    title: str
    isbn: str


@event_type
@dataclass
class BookBorrowed:
    member_name: str


@event_type
@dataclass
class BookReturned:
    pass
```
