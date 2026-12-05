```python
import uuid
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class SubscriptionsExplicitOrderPlaced:
    order_id: uuid.UUID
    amount: Decimal


@reactor
class SubscriptionsExplicitIncomingOrdersReactor:
    async def order_placed(self, event: SubscriptionsExplicitOrderPlaced, context: EventContext) -> None:
        await self._handle_incoming_order(event.order_id, event.amount)

    async def _handle_incoming_order(self, order_id: uuid.UUID, amount: Decimal) -> None: ...
```
