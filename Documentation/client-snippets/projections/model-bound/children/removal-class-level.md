```python
from dataclasses import dataclass, field
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound, removed_with


@event_type
@dataclass
class MbChildrenRemovalClassLineItemAdded:
    item_id: str
    description: str


@event_type
@dataclass
class MbChildrenRemovalClassLineItemRemoved:
    order_id: str
    item_id: str


@dataclass
class MbChildrenRemovalClassOrderLine:
    id: str = ""
    description: str = ""


@model_bound
@dataclass
class MbChildrenRemovalClassOrder:
    id: str = ""
    # In Python the collection owns the child removal rule.
    lines: Annotated[
        list[MbChildrenRemovalClassOrderLine],
        children_from(MbChildrenRemovalClassLineItemAdded, key="item_id", identified_by="id"),
        removed_with(MbChildrenRemovalClassLineItemRemoved, key="item_id", parent_key="order_id"),
    ] = field(default_factory=list)
```
