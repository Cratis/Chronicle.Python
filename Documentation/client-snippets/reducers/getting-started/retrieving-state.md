```python
import uuid

from cratis_chronicle import EventStore


class OrderService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def get_order_summary(self, order_id: uuid.UUID) -> OrderSummary | None:
        return await self._store.read_models.get_instance_by_key(OrderSummary, str(order_id))
```
