```python
from cratis_chronicle import EventStore


async def register_employee(store: EventStore, employee_id: str, first_name: str, last_name: str) -> None:
    await store.event_log.append(employee_id, EventsIndexEmployeeRegistered(first_name, last_name))
```
