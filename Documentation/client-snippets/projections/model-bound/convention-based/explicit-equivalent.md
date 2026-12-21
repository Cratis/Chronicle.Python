```python
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class ExplicitConventionUserRegistered:
    name: str
    email: str
    registered_at: datetime


@model_bound
@dataclass
class ExplicitConventionUser:
    id: str = ""
    name: Annotated[str, set_from(ExplicitConventionUserRegistered, "name")] = ""
    email: Annotated[str, set_from(ExplicitConventionUserRegistered, "email")] = ""
    registered_at: Annotated[datetime | None, set_from(ExplicitConventionUserRegistered, "registered_at")] = None
```
