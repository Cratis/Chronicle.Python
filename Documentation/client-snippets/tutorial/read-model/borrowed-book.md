```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class BorrowedBook:
    member_name: str = ""


@projection(BorrowedBook)
class BorrowedBookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(BookBorrowed)
        builder.removed_with(BookReturned)
```
