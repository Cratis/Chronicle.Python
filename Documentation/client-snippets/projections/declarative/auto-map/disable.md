```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AutoMapDisabledAccountRegistered:
    account_name: str
    contact_email: str


@dataclass
class AutoMapDisabledAccount:
    name: str = ""
    email: str = ""
    created_at: datetime | None = None


@projection(AutoMapDisabledAccount)
class AutoMapDisabledAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.no_auto_map()
        (
            builder.from_(AutoMapDisabledAccountRegistered)
            .set("name", from_="account_name")
            .set("email", from_="contact_email")
            .set("created_at", from_context="occurred")
        )
```
