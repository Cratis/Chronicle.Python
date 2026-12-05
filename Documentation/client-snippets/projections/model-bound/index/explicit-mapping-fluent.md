```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class MbIndexExplicitAccountOpened:
    name: str
    initial_balance: Decimal


@dataclass
class MbIndexExplicitAccountInfo:
    name: str = ""
    balance: Decimal = Decimal(0)


@projection(MbIndexExplicitAccountInfo)
class MbIndexExplicitAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(MbIndexExplicitAccountOpened).set("balance", from_="initial_balance")
```
