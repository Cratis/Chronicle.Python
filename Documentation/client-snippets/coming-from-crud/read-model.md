```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, projection


@dataclass
class CrudComparisonCustomerCard:
    name: str = ""
    address: str = ""
    times_relocated: int = 0


@projection(CrudComparisonCustomerCard)
class CrudComparisonCustomerCardProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(CrudComparisonCustomerRegistered).set("name").set("address")
        builder.from_(CrudComparisonAddressChanged).set("address").count("times_relocated")
```
