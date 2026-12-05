```python
import uuid
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventStore, event_type


@event_type
@dataclass
class OrderPlaced:
    total_amount: Decimal


class MetadataExampleService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def place_order(self, total_amount: Decimal) -> None:
        await self._store.event_log.append(
            uuid.uuid4(),
            OrderPlaced(total_amount),
            tags=["priority"],
            event_source_type="order",
            event_stream_type="fulfillment",
        )
```
