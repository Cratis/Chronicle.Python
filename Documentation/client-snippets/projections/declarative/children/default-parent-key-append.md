```python
from cratis_chronicle import EventStore


class GroupMembershipWithDefaultParentKey:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def add_user_to_group(self, group_id: str, user_id: str, role: str) -> None:
        # The group is the event source, so it becomes the parent key.
        result = await self._store.event_log.append(group_id, UserAddedWithDefaultParentKey(user_id, role))
        result.raise_if_failed()
```
