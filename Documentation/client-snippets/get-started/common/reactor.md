```python
from cratis_chronicle import EventContext, reactor


@reactor
class GetStartedBookReturnedNotifier:
    def returned(self, event: GetStartedBookReturned, context: EventContext) -> None:
        # context.event_source_id is the book id this happened to
        print(f"Book {context.event_source_id} was returned — notify the next member in line.")
```
