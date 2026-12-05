```python
from cratis_chronicle import ProjectionBuilder, projection

# Using a constant instead of a raw string keeps the sequence identifier consistent
# wherever it is referenced.
ORDER_MANAGEMENT = "order-management"


@projection(DecFromEventSequenceOrder, event_sequence=ORDER_MANAGEMENT)
class DecFromEventSequenceOrderProjectionWithConstant:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFromEventSequenceOrderCreated)
```
