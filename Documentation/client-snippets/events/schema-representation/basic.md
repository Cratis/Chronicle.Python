```python
from dataclasses import dataclass

from cratis_chronicle import concept


# A concept serializes as the value it wraps, and its JSON schema describes a string, not an object.
@concept
@dataclass(frozen=True)
class PostalCode:
    value: str
```
