```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_value


@event_type
@dataclass
class MbSetValueSubscriptionStarted:
    pass


@event_type
@dataclass
class MbSetValueSubscriptionPaused:
    pass


@event_type
@dataclass
class MbSetValueSubscriptionCanceled:
    pass


@model_bound
@dataclass
class MbSetValueSubscription:
    id: str = ""
    state: Annotated[
        str,
        set_value(MbSetValueSubscriptionStarted, "active"),
        set_value(MbSetValueSubscriptionPaused, "paused"),
        set_value(MbSetValueSubscriptionCanceled, "canceled"),
    ] = ""
```
