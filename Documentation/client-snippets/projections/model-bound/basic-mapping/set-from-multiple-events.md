```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import event_type, model_bound, set_from


@event_type
@dataclass
class AccountOpenedForRename:
    account_name: str


@event_type
@dataclass
class AccountRenamedForRename:
    new_name: str


@model_bound
@dataclass
class RenameableAccount:
    id: str = ""
    name: Annotated[
        str,
        set_from(AccountOpenedForRename, "account_name"),
        set_from(AccountRenamedForRename, "new_name"),
    ] = ""
```
