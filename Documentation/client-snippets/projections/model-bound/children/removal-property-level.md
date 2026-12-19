```python
from dataclasses import dataclass, field
from typing import Annotated

from cratis_chronicle import children_from, event_type, model_bound, removed_with


@event_type
@dataclass
class MbChildrenRemovalPropertyLineItemAdded:
    item_id: str
    description: str


@event_type
@dataclass
class MbChildrenRemovalPropertyLineItemRemoved:
    item_id: str


@dataclass
class MbChildrenRemovalPropertyOrderLine:
    id: str = ""
    description: str = ""


@model_bound
@dataclass
class MbChildrenRemovalPropertyOrder:
    id: str = ""
    lines: Annotated[
        list[MbChildrenRemovalPropertyOrderLine],
        children_from(MbChildrenRemovalPropertyLineItemAdded, key="item_id", identified_by="id"),
        removed_with(MbChildrenRemovalPropertyLineItemRemoved, key="item_id"),
    ] = field(default_factory=list)
```
