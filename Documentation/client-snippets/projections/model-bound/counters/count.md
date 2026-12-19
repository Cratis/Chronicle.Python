```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import count, event_type, model_bound


@event_type
@dataclass
class MbCountersOrderPlaced:
    pass


@event_type
@dataclass
class MbCountersOrderCancelled:
    pass


@model_bound
@dataclass
class MbCountersEventMetrics:
    id: str = ""
    total_orders: Annotated[int, count(MbCountersOrderPlaced)] = 0
    cancelled_orders: Annotated[int, count(MbCountersOrderCancelled)] = 0
```
