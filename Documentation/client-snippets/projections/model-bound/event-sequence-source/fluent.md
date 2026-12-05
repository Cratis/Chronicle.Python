```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbEventSeqFluentOrderPlaced:
    amount: Decimal


@dataclass
class MbEventSeqFluentOrderSummary:
    total_amount: Decimal = Decimal(0)


@projection(MbEventSeqFluentOrderSummary, event_sequence="custom-sequence")
class MbEventSeqFluentOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbEventSeqFluentOrderPlaced).set("total_amount", from_="amount")
```
