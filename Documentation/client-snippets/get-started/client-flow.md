```python title="main.py"
from cratis_chronicle import ChronicleClient

async with ChronicleClient() as client:
    store = await client.get_event_store("ChronicleConsole")

    await store.event_log.append("some-event-source", TestEvent("Hello world!"))
```
