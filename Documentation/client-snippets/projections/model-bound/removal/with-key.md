```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, removed_with, set_from


@event_type
@dataclass
class MbRemovalWithKeyAccountOpened:
    name: str


@event_type
@dataclass
class MbRemovalWithKeyAccountClosed:
    account_id: str


@removed_with(MbRemovalWithKeyAccountClosed, key="account_id")
@model_bound
@dataclass
class MbRemovalWithKeyAccount:
    id: str = ""
    name: Annotated[str, set_from(MbRemovalWithKeyAccountOpened, "name")] = ""
```
