```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class ChoosingStyleBookStatusFluent:
    id: str = ""
    title: str | None = None
    isbn: str | None = None
    is_borrowed: bool = False
    borrowed_by: str | None = None


@projection(ChoosingStyleBookStatusFluent)
class ChoosingStyleBookStatusProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(ChoosingStyleBookRegistered)
            .set_from_event_source_id("id")
            .set("title")
            .set("isbn")
            .set_value("is_borrowed", False)
            .set_value("borrowed_by", None)
        )
        (
            builder.from_(ChoosingStyleBookBorrowed)
            .set_from_event_source_id("id")
            .set_value("is_borrowed", True)
            .set("borrowed_by", from_="member_name")
        )
        (
            builder.from_(ChoosingStyleBookReturned)
            .set_from_event_source_id("id")
            .set_value("is_borrowed", False)
            .set_value("borrowed_by", None)
        )
```
