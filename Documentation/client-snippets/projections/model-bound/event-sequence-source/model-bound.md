```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class MbEventSeqOrderPlaced:
    amount: Decimal


@model_bound(event_sequence="custom-sequence")
@dataclass
class MbEventSeqOrderSummary:
    id: str = ""
    total_amount: Annotated[Decimal, set_from(MbEventSeqOrderPlaced, "amount")] = Decimal(0)
```
