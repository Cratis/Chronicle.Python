```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import decrement, event_type, increment, model_bound


@event_type
@dataclass
class MbCountersUserConnected:
    pass


@event_type
@dataclass
class MbCountersUserDisconnected:
    pass


@model_bound
@dataclass
class MbCountersServerStatistics:
    server_id: str = ""
    active_connections: Annotated[
        int,
        increment(MbCountersUserConnected),
        decrement(MbCountersUserDisconnected),
    ] = 0
```
