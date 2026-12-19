```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class MbEventSeqLocalEvent:
    data: str


# The event log is the default event sequence.
@model_bound
@dataclass
class MbEventSeqLocalSnapshot:
    id: str = ""
    data: Annotated[str, set_from(MbEventSeqLocalEvent, "data")] = ""
```
