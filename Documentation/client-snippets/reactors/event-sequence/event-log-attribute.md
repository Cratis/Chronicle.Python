```python
import uuid
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import EVENT_LOG, EventContext, event_type, reactor


@event_type
@dataclass
class OrderPlaced:
    order_id: uuid.UUID


# EVENT_LOG is the default; naming it states the intent.
@reactor(event_sequence=EVENT_LOG)
class LocalAuditReactor:
    async def order_placed(self, event: OrderPlaced, context: EventContext) -> None:
        await self._write_audit(event.order_id, context.occurred)

    async def _write_audit(self, order_id: uuid.UUID, occurred: datetime | None) -> None: ...
```
