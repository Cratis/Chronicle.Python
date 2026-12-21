```python
from dataclasses import dataclass

from cratis_chronicle import concept, event_type


# When passing one of these values as an event source ID, use its .value string.
@concept
@dataclass(frozen=True)
class MemberId:
    value: str


@concept
@dataclass(frozen=True)
class Isbn:
    value: str


@event_type
@dataclass
class BookReserved:
    member_id: MemberId
    isbn: Isbn
```
