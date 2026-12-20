```python
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from cratis_chronicle import EventContext, EventStore, event_type, reactor


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


async def place_priority_order(store: EventStore, total_amount: Decimal) -> None:
    result = await store.event_log.append(uuid4(), OrderPlaced(total_amount), tags=["priority"])
    result.raise_if_failed()


@reactor
class PriorityOrderNotifier:
    def placed(self, event: OrderPlaced, context: EventContext) -> None:
        # Python receives all OrderPlaced events; this check limits the work, not delivery.
        if "priority" in context.tags:
            self._notify(context.event_source_id, event.total_amount)

    def _notify(self, order_id: str, total_amount: Decimal) -> None: ...
```
