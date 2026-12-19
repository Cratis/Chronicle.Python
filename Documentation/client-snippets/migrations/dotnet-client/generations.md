```python
from dataclasses import dataclass

from cratis_chronicle import event_type


# Both shapes use the same event type id. The generation number identifies the schema.
@event_type(id="dotnet-client-author-registered", generation=2)
@dataclass(frozen=True)
class MigrationsDotnetClientAuthorRegistered:
    first_name: str
    last_name: str


@event_type(id="dotnet-client-author-registered", generation=1)
@dataclass(frozen=True)
class MigrationsDotnetClientAuthorRegisteredV1:
    name: str
```
