```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecFunctionsAccountOpened:
    number: str


@event_type
@dataclass
class DecFunctionsMoneyDeposited:
    amount: float


@event_type
@dataclass
class DecFunctionsMoneyWithdrawn:
    amount: float


@dataclass
class DecFunctionsAccount:
    number: str = ""
    balance: float = 0.0


@projection(DecFunctionsAccount)
class DecFunctionsAccountProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(DecFunctionsAccountOpened).set_value("balance", 0)
        builder.from_(DecFunctionsMoneyDeposited).add("balance", from_="amount")
        builder.from_(DecFunctionsMoneyWithdrawn).subtract("balance", from_="amount")
```
