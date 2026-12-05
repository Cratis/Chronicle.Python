```python
import uuid
from dataclasses import dataclass

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class SubscriptionsOutboxInboxOrderPlaced:
    order_id: uuid.UUID


@reactor
class SubscriptionsOutboxInboxIncomingOrdersReactor:
    async def order_placed(self, event: SubscriptionsOutboxInboxOrderPlaced, context: EventContext) -> None:
        # Handles OrderPlaced events from any subscribed source event store
        await self._process(event.order_id)

    async def _process(self, order_id: uuid.UUID) -> None: ...
```
