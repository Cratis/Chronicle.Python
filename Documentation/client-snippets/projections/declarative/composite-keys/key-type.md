```python
from dataclasses import dataclass


@dataclass
class CompositeOrderKey:
    customer_id: str
    order_number: str
```
