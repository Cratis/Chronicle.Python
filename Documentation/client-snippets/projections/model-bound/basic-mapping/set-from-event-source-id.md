```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from_event_source_id


@event_type
@dataclass
class OrderPlacedWithSourceId:
    customer_name: str


@model_bound
@dataclass
class OrderEventSourceReference:
    id: str = ""
    source: Annotated[str, set_from_event_source_id(OrderPlacedWithSourceId)] = ""
```
