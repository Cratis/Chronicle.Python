```python
import uuid
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class EmptyChildrenOrderPlaced:
    customer: str


@event_type
@dataclass
class EmptyChildrenLineItemAdded:
    item_id: uuid.UUID
    product_name: str
    quantity: int


@dataclass
class EmptyChildrenLineItem:
    id: uuid.UUID | None = None
    product_name: str = ""
    quantity: int = 0


# A default of an empty list: an order with no line items reads back as [],
# so iterating lines never needs a guard.
@dataclass
class EmptyChildrenOrder:
    customer: str = ""
    lines: list[EmptyChildrenLineItem] = field(default_factory=list)


# A default of None: "no line items yet" stays distinguishable from "an empty list".
@dataclass
class EmptyChildrenDraftOrder:
    customer: str = ""
    lines: list[EmptyChildrenLineItem] | None = None


@projection(EmptyChildrenOrder)
class EmptyChildrenOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(EmptyChildrenOrderPlaced)
        builder.children("lines", identified_by="id").from_(EmptyChildrenLineItemAdded, key="item_id")


@projection(EmptyChildrenDraftOrder)
class EmptyChildrenDraftOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(EmptyChildrenOrderPlaced)
        builder.children("lines", identified_by="id").from_(EmptyChildrenLineItemAdded, key="item_id")
```
