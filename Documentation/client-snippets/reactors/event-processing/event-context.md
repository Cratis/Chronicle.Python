```python
import uuid
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class AccountClosed:
    account_id: uuid.UUID


@reactor
class AuditReactor:
    def account_closed(self, event: AccountClosed, context: EventContext) -> None:
        self._write_audit(event.account_id, context.occurred, context.event_source_id)

    def _write_audit(self, account_id: uuid.UUID, occurred: datetime | None, event_source_id: str) -> None: ...
```
