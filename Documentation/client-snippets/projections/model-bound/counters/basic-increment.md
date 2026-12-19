```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, increment, model_bound


@event_type
@dataclass
class MbCountersUserLoggedIn:
    pass


@model_bound
@dataclass
class MbCountersUserStatistics:
    user_id: str = ""
    login_count: Annotated[int, increment(MbCountersUserLoggedIn)] = 0
```
