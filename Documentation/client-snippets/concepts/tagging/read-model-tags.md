```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import event_type, from_event, tag


@event_type
@dataclass
class TaggingConceptsSalesReportUpdated:
    total_sales: Decimal
    order_count: int


# The tags are registered on this model-bound projection.
@tag("Reporting", "Analytics")
@from_event(TaggingConceptsSalesReportUpdated)
@dataclass
class TaggingConceptsSalesReport:
    total_sales: Decimal = Decimal(0)
    order_count: int = 0


await store.event_types.register(TaggingConceptsSalesReportUpdated)
await store.projections.register(TaggingConceptsSalesReport)
```
