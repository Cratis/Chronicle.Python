```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class CamelCasingUserReadModel:
    first_name: str = ""
    last_name: str = ""
    email_address: str = ""
    registration_date: datetime | None = None
```
