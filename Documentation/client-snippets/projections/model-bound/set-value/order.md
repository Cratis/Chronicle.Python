```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from, set_value


@event_type
@dataclass
class MbSetValueOrderPlaced:
    customer_name: str


@event_type
@dataclass
class MbSetValueOrderCanceled:
    pass


@model_bound
@dataclass
class MbSetValueOrder:
    id: str = ""
    customer_name: Annotated[str, set_from(MbSetValueOrderPlaced, "customer_name")] = ""
    status: Annotated[
        str,
        set_value(MbSetValueOrderPlaced, "active"),
        set_value(MbSetValueOrderCanceled, "canceled"),
    ] = ""
```
