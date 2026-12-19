```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, from_event, set_value


@event_type
@dataclass
class MbClearingShiftPlanned:
    assignee: str
    hours: int


@event_type
@dataclass
class MbClearingShiftReleased:
    pass


@from_event(MbClearingShiftPlanned)
@dataclass
class MbClearingShift:
    id: str = ""
    assignee: Annotated[str | None, set_value(MbClearingShiftReleased, None)] = None
    hours: Annotated[int | None, set_value(MbClearingShiftReleased, None)] = None
```
