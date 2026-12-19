```python
from dataclasses import dataclass

from cratis_chronicle import event_type, from_event, model_bound


@event_type
@dataclass
class StableIdentityAccountOpened:
    name: str


# Before a rename, this read model was Accounts.AccountInfo.
# Keep its previous projection ID while renaming the class.
@model_bound(id="Accounts.AccountInfo")
@from_event(StableIdentityAccountOpened)
@dataclass
class StableIdentityRenamedAccountInfo:
    id: str = ""
    name: str = ""
```
