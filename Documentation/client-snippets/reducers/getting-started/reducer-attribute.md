```python
from cratis_chronicle import reducer


@reducer(OrderSummary, id="order-summary", event_sequence="order-events")
class OrderSummaryReducer:
    def created(self, event: OrderCreated, current: OrderSummary | None) -> OrderSummary: ...
```
