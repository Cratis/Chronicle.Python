```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecJoinsMultipleEmployeeAssigned:
    group_id: str
    department_id: str
    location_id: str


@event_type
@dataclass
class DecJoinsMultipleGroupCreated:
    name: str


@event_type
@dataclass
class DecJoinsMultipleDepartmentCreated:
    name: str


@event_type
@dataclass
class DecJoinsMultipleLocationUpdated:
    address: str


@dataclass
class DecJoinsMultipleEmployeeSummary:
    group_id: str | None = None
    group_name: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    location_id: str | None = None
    location_address: str | None = None


@projection(DecJoinsMultipleEmployeeSummary)
class DecJoinsMultipleEmployeeSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecJoinsMultipleEmployeeAssigned)
        builder.join(DecJoinsMultipleGroupCreated, on="group_id").set("group_name", from_="name")
        builder.join(DecJoinsMultipleDepartmentCreated, on="department_id").set("department_name", from_="name")
        builder.join(DecJoinsMultipleLocationUpdated, on="location_id").set("location_address", from_="address")
```
