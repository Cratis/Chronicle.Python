```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from_context, set_from_event_source_id


@event_type
@dataclass
class AccountOpenedForWeeklyAudit:
    name: str


@model_bound
@dataclass
class WeeklyAccountAudit:
    id: Annotated[str, set_from_event_source_id(AccountOpenedForWeeklyAudit)] = ""
    opened_week: Annotated[int, set_from_context(AccountOpenedForWeeklyAudit, "occurred.Week()")] = 0
    opened_week_year: Annotated[int, set_from_context(AccountOpenedForWeeklyAudit, "occurred.WeekYear()")] = 0
    # Python declares the update-week mapping explicitly for each event type.
    last_updated_week: Annotated[int, set_from_context(AccountOpenedForWeeklyAudit, "occurred.Week()")] = 0
```
