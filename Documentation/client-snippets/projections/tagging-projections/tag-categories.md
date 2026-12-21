```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection, tag


@event_type
@dataclass
class TaggingInventoryCounted:
    quantity: int


@dataclass
class TaggingInventoryCount:
    quantity: int = 0


@tag("Sales", "Inventory", "Customer")  # By domain
@tag("Analytics", "Reporting", "Dashboard", "Search")  # By purpose
@tag("Executive", "Operations", "Finance")  # By stakeholder
@tag("Immediate", "Eventual")  # By consistency model
@tag("Aggregates", "Lists", "Details")  # By data type
@projection(TaggingInventoryCount)
class TaggingInventoryCountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(TaggingInventoryCounted)
```
