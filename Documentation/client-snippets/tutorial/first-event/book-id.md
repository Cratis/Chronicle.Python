```python
from __future__ import annotations

import uuid
from dataclasses import dataclass

from cratis_chronicle import concept


@concept
@dataclass(frozen=True)
class BookId:
    value: uuid.UUID

    @classmethod
    def new(cls) -> BookId:
        return cls(uuid.uuid4())
```
