```python
from dataclasses import dataclass, field

from cratis_chronicle import ProjectionBuilder, event_type, projection


@dataclass
class InitialValuesAddress:
    street: str = ""
    city: str = ""


@event_type
@dataclass
class InitialValuesCustomerRegistered:
    name: str


@dataclass
class InitialValuesCustomerRecord:
    name: str = ""
    addresses: list[InitialValuesAddress] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@projection(InitialValuesCustomerRecord)
class InitialValuesCustomerRecordProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(InitialValuesCustomerRegistered)
```
