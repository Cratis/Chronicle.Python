```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import model_bound, set_from, set_from_event_source_id, set_value


@model_bound
@dataclass
class ChoosingStyleBookStatusModelBound:
    id: Annotated[
        str,
        set_from_event_source_id(ChoosingStyleBookRegistered),
        set_from_event_source_id(ChoosingStyleBookBorrowed),
        set_from_event_source_id(ChoosingStyleBookReturned),
    ] = ""
    title: Annotated[str | None, set_from(ChoosingStyleBookRegistered)] = None
    isbn: Annotated[str | None, set_from(ChoosingStyleBookRegistered)] = None
    is_borrowed: Annotated[
        bool,
        set_value(ChoosingStyleBookRegistered, False),
        set_value(ChoosingStyleBookBorrowed, True),
        set_value(ChoosingStyleBookReturned, False),
    ] = False
    # The Python client cannot mark borrowed_by as personal data in the schema yet.
    borrowed_by: Annotated[
        str | None,
        set_from(ChoosingStyleBookBorrowed, "member_name"),
        set_value(ChoosingStyleBookRegistered, None),
        set_value(ChoosingStyleBookReturned, None),
    ] = None
```
