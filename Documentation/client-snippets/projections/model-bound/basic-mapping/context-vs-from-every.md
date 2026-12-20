```python
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from_context, set_from_event_source_id


@event_type
@dataclass
class OrderPlacedForLifecycle:
    customer_name: str


@event_type
@dataclass
class OrderShippedForLifecycle:
    tracking_number: str


@model_bound
@dataclass
class OrderLifecycle:
    id: Annotated[
        str,
        set_from_event_source_id(OrderPlacedForLifecycle),
        set_from_event_source_id(OrderShippedForLifecycle),
    ] = ""
    placed_at: Annotated[datetime | None, set_from_context(OrderPlacedForLifecycle, "occurred")] = None
    shipped_at: Annotated[datetime | None, set_from_context(OrderShippedForLifecycle, "occurred")] = None
    # Python declares the shared timestamp mapping once per handled event type.
    last_modified: Annotated[
        datetime | None,
        set_from_context(OrderPlacedForLifecycle, "occurred"),
        set_from_context(OrderShippedForLifecycle, "occurred"),
    ] = None
```
