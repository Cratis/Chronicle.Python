```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type


@event_type
@dataclass
class OrderPlaced:
    customer_email: str
    total_amount: Decimal
```
