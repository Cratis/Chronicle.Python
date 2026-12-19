```python
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from cratis_chronicle import event_type, model_bound, not_rewindable, set_from


@event_type
@dataclass
class MbNotRewindableAuditEvent:
    message: str
    occurred_at: datetime


@not_rewindable
@model_bound
@dataclass
class MbNotRewindableAuditLog:
    id: str = ""
    message: Annotated[str, set_from(MbNotRewindableAuditEvent, "message")] = ""
    timestamp: Annotated[datetime | None, set_from(MbNotRewindableAuditEvent, "occurred_at")] = None
```
