```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class CompositeOrder:
    id: CompositeOrderKey
    customer_name: str
    order_date: datetime
    shipped_date: datetime | None = None
```
