```python
from dataclasses import dataclass


# The Python client cannot mark borrowed_by as personal data yet.
@dataclass
class ChoosingStyleBookStatus:
    id: str = ""
    title: str | None = None
    isbn: str | None = None
    is_borrowed: bool = False
    borrowed_by: str | None = None
```
