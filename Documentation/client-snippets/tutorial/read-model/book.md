```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class Book:
    title: str = ""
    isbn: str = ""
    on_loan: bool = False
    borrowed_by: str | None = None


@projection(Book)
class BookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # title and isbn map by name; each Book is keyed by the book's event source id.
        builder.from_(BookAdded).set_value("on_loan", False)
        builder.from_(BookBorrowed).set_value("on_loan", True).set("borrowed_by", from_="member_name")
        builder.from_(BookReturned).set_value("on_loan", False)
```
