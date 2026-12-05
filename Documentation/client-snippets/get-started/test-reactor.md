```python title="The reactor - does something when it happens"
from cratis_chronicle import reactor


@reactor
class TestReactor:
    def react(self, event: TestEvent) -> None:
        print(f"Received event with message: {event.message}")
```
