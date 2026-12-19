```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_value


@event_type
@dataclass
class MbSetValueThingHappened:
    pass


@model_bound
@dataclass
class MbSetValueThing:
    id: str = ""
    status_label: Annotated[str, set_value(MbSetValueThingHappened, "pending")] = ""
    priority: Annotated[int, set_value(MbSetValueThingHappened, 42)] = 0
    is_active: Annotated[bool, set_value(MbSetValueThingHappened, True)] = False
    score: Annotated[float, set_value(MbSetValueThingHappened, 3.14)] = 0.0
```
