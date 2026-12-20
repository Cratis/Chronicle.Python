```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reactor


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


@reactor
class FastTrackOrderNotifier:
    def placed(self, event: OrderPlaced, context: EventContext) -> None:
        # Python checks for either tag after the event is delivered.
        if "priority" in context.tags or "express" in context.tags:
            self._notify(context.event_source_id, event.total_amount)

    def _notify(self, order_id: str, total_amount: Decimal) -> None: ...
```
