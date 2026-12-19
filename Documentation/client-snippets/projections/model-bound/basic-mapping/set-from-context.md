```python
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from, set_from_context


@event_type
@dataclass
class OrderPlacedForAudit:
    customer_name: str


@model_bound
@dataclass
class AuditedOrder:
    id: str = ""
    customer_name: Annotated[str, set_from(OrderPlacedForAudit, "customer_name")] = ""
    ordered_at: Annotated[datetime | None, set_from_context(OrderPlacedForAudit, "occurred")] = None
```
