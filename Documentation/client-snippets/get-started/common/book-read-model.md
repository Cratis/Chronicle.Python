```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class GetStartedBook:
    title: str = ""
    isbn: str = ""
    on_loan: bool = False
    borrowed_by: str | None = None


@projection(GetStartedBook)
class GetStartedBookProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Same-named properties (title, isbn) are mapped automatically; the key is the book's event source id.
        builder.from_(GetStartedBookAdded).set_value("on_loan", False)
        builder.from_(GetStartedBookBorrowed).set_value("on_loan", True).set("borrowed_by", from_="member_name")
        builder.from_(GetStartedBookReturned).set_value("on_loan", False)
```
