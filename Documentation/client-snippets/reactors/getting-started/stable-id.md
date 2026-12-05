```python
from cratis_chronicle import reactor


@reactor(id="order-notifications")
class NamedOrderNotificationsReactor:
    async def placed(self, event: OrderPlaced) -> None: ...
```
