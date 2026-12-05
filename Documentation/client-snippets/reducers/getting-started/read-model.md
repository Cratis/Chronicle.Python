```python
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass
class OrderSummary:
    order_id: uuid.UUID
    total_amount: Decimal
    item_count: int
    last_updated: datetime | None
```
