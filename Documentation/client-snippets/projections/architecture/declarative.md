```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class CatalogItemAdded:
    category: str


@dataclass
class ArchitectureDeclarativeSummary:
    category: str = ""
    count: int = 0


@projection(ArchitectureDeclarativeSummary)
class ArchitectureDeclarativeSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CatalogItemAdded, key="category").count("count")
```
