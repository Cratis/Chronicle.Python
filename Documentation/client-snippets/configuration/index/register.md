```python
from cratis_chronicle import ChronicleClient


async def run() -> None:
    async with ChronicleClient("chronicle://localhost:35000") as client:
        store = await client.get_event_store("my-store")
```
