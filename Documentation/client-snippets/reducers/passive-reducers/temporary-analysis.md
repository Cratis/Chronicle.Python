```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import read_model


@read_model(passive=True)
@dataclass
class CustomerBehaviorAnalysis:
    unique_customers: int
    average_order_value: Decimal
    # JSON object keys are strings.
    orders_by_hour: dict[str, int]
```
