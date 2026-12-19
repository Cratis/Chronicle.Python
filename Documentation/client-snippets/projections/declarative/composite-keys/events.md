```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import event_type


@event_type
@dataclass
class CompositeOrderCreated:
    customer_id: str
    order_number: str
    customer_name: str
    order_date: datetime


@event_type
@dataclass
class CompositeOrderShipped:
    customer_id: str
    order_number: str
    shipped_date: datetime


@event_type
@dataclass
class CompositeUserAction:
    user_id: str
    action: str
    details: str
```
