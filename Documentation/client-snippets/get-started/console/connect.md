```python
import asyncio

from cratis_chronicle import ChronicleClient


async def main() -> None:
    # Without arguments the client connects to the local development kernel on chronicle://localhost:35000
    async with ChronicleClient() as client:
        store = await client.get_event_store("Quickstart")
        print(f"Connected to event store: {store.name}")

        # Use store inside this block — appending, querying, and so on.


asyncio.run(main())
```
