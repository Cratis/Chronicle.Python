```python
from datetime import datetime

result = await store.event_log.append(
    event_source_id,
    OrderPlaced(customer_id, total),
    occurred=datetime.fromisoformat("2024-01-15T10:30:00+00:00"),
)
```
