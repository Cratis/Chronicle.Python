```python
from cratis_chronicle import EventStore


class GroupMembershipWithEventParentKey:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def add_user_to_group(self, user_id: str, group_id: str, role: str) -> None:
        # The user is the event source; group_id in the event identifies the parent group.
        result = await self._store.event_log.append(user_id, UserAddedWithEventParentKey(group_id, user_id, role))
        result.raise_if_failed()
```
