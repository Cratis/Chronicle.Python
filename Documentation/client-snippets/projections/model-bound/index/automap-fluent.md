```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbIndexAutoMapAccountOpened:
    name: str
    balance: Decimal


@dataclass
class MbIndexAutoMapAccountInfo:
    name: str = ""
    balance: Decimal = Decimal(0)


@projection(MbIndexAutoMapAccountInfo)
class MbIndexAutoMapAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbIndexAutoMapAccountOpened)
```
