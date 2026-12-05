```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, ProjectionBuilder, event_type, projection


@event_type
@dataclass
class StructuralDepsBookBorrowed:
    book_id: str


@event_type
@dataclass
class StructuralDepsBookReturned:
    book_id: str


@dataclass
class StructuralDepsBorrowedBook:
    book_id: str = ""


@projection(StructuralDepsBorrowedBook)
class StructuralDepsBorrowedBooksProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(StructuralDepsBookBorrowed)


my_artifacts = Artifacts.of(
    [StructuralDepsBookBorrowed, StructuralDepsBookReturned, StructuralDepsBorrowedBooksProjection]
)
```
