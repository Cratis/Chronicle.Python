```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DecSetPropsAccount:
    account_number: str = ""
    customer_name: str = ""
    balance: float = 0.0
    is_active: bool = False
    opened_at: datetime | None = None
    last_transaction: datetime | None = None
```
