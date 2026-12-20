```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, from_event, set_value


@event_type
@dataclass
class MbClearingProjectNoted:
    note: str


@event_type
@dataclass
class MbClearingProjectNoteCleared:
    pass


@from_event(MbClearingProjectNoted)
@dataclass
class MbClearingProjectNotes:
    id: str = ""
    note: Annotated[str | None, set_value(MbClearingProjectNoteCleared, None)] = None
```
