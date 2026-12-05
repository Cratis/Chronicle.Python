```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class AutoMapEmployeeHired:
    employee_name: str
    department_id: str


@event_type
@dataclass
class AutoMapDepartmentRenamed:
    department_name: str


@dataclass
class AutoMapEmployee:
    employee_name: str = ""
    department_id: str = ""
    department_name: str = ""


@projection(AutoMapEmployee)
class AutoMapEmployeeProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(AutoMapEmployeeHired)
        builder.join(AutoMapDepartmentRenamed, on="department_id")
```
