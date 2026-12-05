```python
from cratis_chronicle import Artifacts, ChronicleClient

# Reactors are created with no arguments unless an instance factory, such as a container, creates them.
artifacts = Artifacts.of([OrderPlaced, OrderNotificationsReactor], instance_factory=container.resolve)

async with ChronicleClient("chronicle://localhost:35000", artifacts=artifacts) as client:
    # Registers the artifacts and starts the reactor when the event store is first used.
    store = await client.get_event_store("shop")
```
