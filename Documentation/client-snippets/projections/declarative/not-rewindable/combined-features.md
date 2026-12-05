```python
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecNotRewindableOrderReceived:
    order_id: str


@event_type
@dataclass
class DecNotRewindableOrderProcessing:
    order_id: str


@event_type
@dataclass
class DecNotRewindableOrderCompleted:
    order_id: str


@dataclass
class DecNotRewindableOrderStatus:
    status: str = ""
    last_updated_at: datetime | None = None


@projection(DecNotRewindableOrderStatus, event_sequence="order-processing", active=False)
class DecNotRewindableRealTimeOrderStatusProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.not_rewindable()
        statuses = {
            DecNotRewindableOrderReceived: "RECEIVED",
            DecNotRewindableOrderProcessing: "PROCESSING",
            DecNotRewindableOrderCompleted: "COMPLETED",
        }
        for event_class, status in statuses.items():
            builder.from_(event_class).set_value("status", status).set("last_updated_at", from_context="occurred")
```
