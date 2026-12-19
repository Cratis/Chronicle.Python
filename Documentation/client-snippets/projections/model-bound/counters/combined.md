```python
from dataclasses import dataclass
from typing import Annotated

from cratis_chronicle import count, decrement, event_type, increment, model_bound, set_from


@event_type
@dataclass
class MbCountersItemCreated:
    name: str
    initial_quantity: int


@event_type
@dataclass
class MbCountersItemRestocked:
    pass


@event_type
@dataclass
class MbCountersItemSold:
    pass


@model_bound
@dataclass
class MbCountersInventoryItem:
    item_id: str = ""
    name: Annotated[str, set_from(MbCountersItemCreated, "name")] = ""
    quantity: Annotated[
        int,
        set_from(MbCountersItemCreated, "initial_quantity"),
        increment(MbCountersItemRestocked),
        decrement(MbCountersItemSold),
    ] = 0
    restock_count: Annotated[int, count(MbCountersItemRestocked)] = 0
    sales_count: Annotated[int, count(MbCountersItemSold)] = 0
```
