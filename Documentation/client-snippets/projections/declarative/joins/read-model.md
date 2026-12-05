```python
from dataclasses import dataclass


@dataclass
class DecJoinsUser:
    name: str = ""
    email: str = ""
    group_id: str | None = None
    group_name: str | None = None
    group_description: str | None = None
```
