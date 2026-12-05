```python
import enum
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


class InitialValuesUserStatus(enum.Enum):
    INACTIVE = "Inactive"
    ACTIVE = "Active"


@event_type
@dataclass
class InitialValuesUserCreated:
    name: str
    email: str


# The defaults of the read model dataclass are the projection's initial values.
@dataclass
class InitialValuesUserProfile:
    name: str = "Unknown user"
    email: str = ""
    status: InitialValuesUserStatus = InitialValuesUserStatus.INACTIVE
    created_at: datetime = datetime(1970, 1, 1)
    last_login: datetime | None = None
    login_count: int = 0
    is_verified: bool = False


@projection(InitialValuesUserProfile)
class InitialValuesUserProfileProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(InitialValuesUserCreated)
            .set_value("status", InitialValuesUserStatus.ACTIVE.value)
            .set("created_at", from_context="occurred")
        )
```
