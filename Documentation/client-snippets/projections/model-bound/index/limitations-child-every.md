```python
from dataclasses import dataclass, field
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ChildAuditOrderPlaced:
    customer_name: str


@event_type
@dataclass
class ChildAuditItemAddedToOrder:
    product_id: str
    quantity: int


@event_type
@dataclass
class ChildAuditProductRenamed:
    name: str


@dataclass
class ChildAuditLine:
    product_id: str = ""
    quantity: int = 0
    product_name: str = ""
    last_updated: datetime | None = None


@dataclass
class ChildAuditOrder:
    customer_name: str = ""
    lines: list[ChildAuditLine] = field(default_factory=list)


@projection(ChildAuditOrder)
class ChildAuditOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ChildAuditOrderPlaced)
        lines = builder.children("lines", identified_by="product_id")
        # Python maps the timestamp on both handlers instead of using an every-event rule.
        lines.from_(ChildAuditItemAddedToOrder, key="product_id").set("last_updated", from_context="occurred")
        lines.join(ChildAuditProductRenamed, on="product_id").set("product_name", from_="name").set(
            "last_updated", from_context="occurred"
        )
```
