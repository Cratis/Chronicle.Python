```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class UserRegisteredForContact:
    name: str
    email: str


@model_bound
@dataclass
class UserContact:
    id: str = ""
    email: Annotated[str, set_from(UserRegisteredForContact, "email")] = ""
    name: Annotated[str, set_from(UserRegisteredForContact, "name")] = ""
```
