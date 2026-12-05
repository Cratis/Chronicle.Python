```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecFunctionsItemAdded:
    name: str


@event_type
@dataclass
class DecFunctionsItemRemoved:
    name: str


@dataclass
class DecFunctionsInventory:
    quantity: int = 0


@projection(DecFunctionsInventory)
class DecFunctionsInventoryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFunctionsItemAdded).increment("quantity")
        builder.from_(DecFunctionsItemRemoved).decrement("quantity")
```
