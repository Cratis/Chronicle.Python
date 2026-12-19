```python
from cratis_chronicle import ProjectionBuilder, projection


@projection(CompositeOrder)
class CompositeOrderProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        # Composite expressions use the camelCase wire names of key members and event properties.
        order_key = "$composite(customerId=customerId,orderNumber=orderNumber)"
        builder.from_(CompositeOrderCreated, key=order_key)
        builder.from_(CompositeOrderShipped, key=order_key)
```
