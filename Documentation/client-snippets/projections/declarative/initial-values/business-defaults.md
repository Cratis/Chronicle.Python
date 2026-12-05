```python
import enum
from dataclasses import dataclass
from datetime import datetime

from cratis_chronicle import ProjectionBuilder, event_type, projection


class InitialValuesOrderStatus(enum.Enum):
    DRAFT = "Draft"
    SUBMITTED = "Submitted"


@event_type
@dataclass
class InitialValuesOrderSubmitted:
    customer_name: str
    total_amount: float


@dataclass
class InitialValuesOrderSummary:
    customer_name: str = ""
    status: InitialValuesOrderStatus = InitialValuesOrderStatus.DRAFT
    total_amount: float = 0.0
    submitted_at: datetime = datetime(1970, 1, 1)
    notes: str = "No notes"


@projection(InitialValuesOrderSummary)
class InitialValuesOrderSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(InitialValuesOrderSubmitted)
            .set_value("status", InitialValuesOrderStatus.SUBMITTED.value)
            .set("submitted_at", from_context="occurred")
        )
```
