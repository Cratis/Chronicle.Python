```python
from cratis_chronicle import EventContext, reactor


# A handler takes the event first and, optionally, the EventContext. It may be async or a plain function.
# Each event type is handled by one method of a reactor; what a handler returns is ignored.
@reactor
class HandlerSignatures:
    def method_name(self, event: OrderPlaced) -> None: ...

    def method_name_with_context(self, event: OrderShipped, context: EventContext) -> None: ...

    async def method_name_async(self, event: OrderPaid) -> None: ...

    async def method_name_async_with_context(self, event: OrderCancelled, context: EventContext) -> None: ...
```
