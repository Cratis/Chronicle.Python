```python
from cratis_chronicle import ChronicleClient


async def run() -> None:
    async with ChronicleClient() as client:
        store = await client.get_event_store("my-store")
```
