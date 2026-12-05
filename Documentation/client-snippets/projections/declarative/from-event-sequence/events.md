```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class DecFromEventSequenceOrderCreated:
    order_number: str
    customer_id: str
    total_amount: float


@event_type
@dataclass
class DecFromEventSequenceOrderUpdated:
    order_number: str
    new_total_amount: float


@event_type
@dataclass
class DecFromEventSequenceOrderShipped:
    order_number: str
    shipped_at: datetime
```
