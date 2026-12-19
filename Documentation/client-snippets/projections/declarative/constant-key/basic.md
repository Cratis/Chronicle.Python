```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecConstantKeyOrderPlaced:
    total: Decimal


@dataclass
class DecConstantKeyGlobalCounter:
    total_orders: int = 0


@projection(DecConstantKeyGlobalCounter)
class DecConstantKeyGlobalCounterProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecConstantKeyOrderPlaced, key="$value(global)").count("total_orders")
```
