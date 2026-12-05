```python
from cratis_chronicle import ChronicleClient


class DecPassiveUserService:
    def __init__(self, client: ChronicleClient) -> None:
        self._client = client

    async def get_user_summary(self, user_id: str) -> DecPassiveUserSummary | None:
        store = await self._client.get_event_store("MyStore")
        return await store.read_models.get_instance_by_key(DecPassiveUserSummary, user_id)
```
