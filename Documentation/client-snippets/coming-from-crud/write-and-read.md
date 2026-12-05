```python
from cratis_chronicle import EventStore


class CrudComparisonCustomerAddressUpdater:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def change_address(self, customer_id: str, new_address: str) -> CrudComparisonCustomerCard | None:
        await self._store.event_log.append(customer_id, CrudComparisonAddressChanged(new_address))
        return await self._store.read_models.get_instance_by_key(CrudComparisonCustomerCard, customer_id)
```
