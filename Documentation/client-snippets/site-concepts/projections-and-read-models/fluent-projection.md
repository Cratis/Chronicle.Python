```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class BookStatus:
    id: str = ""
    title: str | None = None
    isbn: str | None = None
    is_borrowed: bool = False
    borrowed_by: str | None = None


@projection(BookStatus)
class BookStatusProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(BookRegistered)
            .set_from_event_source_id("id")
            .set("title")
            .set("isbn")
            .set_value("is_borrowed", False)
            .set_value("borrowed_by", None)
        )
        (
            builder.from_(BookBorrowed)
            .set_from_event_source_id("id")
            .set_value("is_borrowed", True)
            .set("borrowed_by", from_="member_name")
        )
        (
            builder.from_(BookReturned)
            .set_from_event_source_id("id")
            .set_value("is_borrowed", False)
            .set_value("borrowed_by", None)
        )
```
