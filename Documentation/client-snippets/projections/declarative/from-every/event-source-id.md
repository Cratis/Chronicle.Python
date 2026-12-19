```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AccountOpenedDeclarativeEvery:
    owner_name: str


@dataclass
class AccountSummaryDeclarativeEvery:
    account_id: str = ""
    owner_name: str = ""


@projection(AccountSummaryDeclarativeEvery)
class AccountSummaryDeclarativeEveryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Python attaches the source ID mapping to the handled event type.
        builder.from_(AccountOpenedDeclarativeEvery).set_from_event_source_id("account_id")
```
