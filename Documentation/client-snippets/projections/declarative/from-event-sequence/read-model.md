```python
import enum
from dataclasses import dataclass
from datetime import datetime


class DecFromEventSequenceOrderStatus(enum.Enum):
    CREATED = "Created"
    PROCESSING = "Processing"
    SHIPPED = "Shipped"
    DELIVERED = "Delivered"
    CANCELLED = "Cancelled"


@dataclass
class DecFromEventSequenceOrder:
    order_number: str = ""
    customer_id: str = ""
    total_amount: float = 0.0
    status: DecFromEventSequenceOrderStatus = DecFromEventSequenceOrderStatus.CREATED
    created_at: datetime | None = None
    shipped_at: datetime | None = None
```
