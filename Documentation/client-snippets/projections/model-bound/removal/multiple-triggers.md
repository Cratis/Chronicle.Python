```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, removed_with, set_from


@event_type
@dataclass
class MbRemovalMultipleAccountOpened:
    name: str


@event_type
@dataclass
class MbRemovalMultipleAccountClosed:
    pass


@event_type
@dataclass
class MbRemovalMultipleAccountMerged:
    source_account_id: str


@removed_with(MbRemovalMultipleAccountClosed)
@removed_with(MbRemovalMultipleAccountMerged, key="source_account_id")
@model_bound
@dataclass
class MbRemovalMultipleAccount:
    id: str = ""
    name: Annotated[str, set_from(MbRemovalMultipleAccountOpened, "name")] = ""
```
