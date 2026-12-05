```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(DecFromEventSequenceOrder, event_sequence="order-management")
class DecFromEventSequenceOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFromEventSequenceOrderCreated)
        builder.from_(DecFromEventSequenceOrderUpdated)
        builder.from_(DecFromEventSequenceOrderShipped)
```
