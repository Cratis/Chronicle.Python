```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class JoinAuditOrderPlaced:
    product_id: str


@event_type
@dataclass
class JoinAuditProductRenamed:
    name: str


@dataclass
class JoinAuditOrder:
    product_id: str = ""
    product_name: str = ""
    product_renamed_at: datetime | None = None


@projection(JoinAuditOrder)
class JoinAuditOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(JoinAuditOrderPlaced).set("product_id")
        (
            builder.join(JoinAuditProductRenamed, on="product_id")
            .set("product_name", from_="name")
            .set("product_renamed_at", from_context="occurred")
        )
```
