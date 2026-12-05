```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class GetStartedBorrowedBook:
    member_name: str = ""


@projection(GetStartedBorrowedBook)
class GetStartedBorrowedBookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(GetStartedBookBorrowed)
        builder.removed_with(GetStartedBookReturned)
```
