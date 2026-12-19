```python
from uuid import UUID

from cratis_chronicle import EventStore


class ComplianceReadModelsEmployeeService:
    def __init__(self, event_store: EventStore) -> None:
        self._event_store = event_store

    async def get_employee(self, id: UUID) -> ComplianceReadModelsEmployee | None:
        return await self._event_store.read_models.get_instance_by_key(ComplianceReadModelsEmployee, str(id))
```
