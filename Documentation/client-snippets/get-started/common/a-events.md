```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@event_type
@dataclass
class GetStartedBookAdded:
    title: str
    isbn: str


@event_type
@dataclass
class GetStartedBookBorrowed:
    member_name: str


@event_type
@dataclass
class GetStartedBookReturned:
    pass
```
