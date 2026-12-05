```python
from dataclasses import dataclass

from cratis_chronicle import (
    Artifacts,
    ChronicleClient,
    ConstraintBuilder,
    EventContext,
    constraint,
    event_type,
    reactor,
    reducer,
)


@event_type
@dataclass
class OrderPlaced:
    total: float


@dataclass
class OrderTotal:
    total: float = 0.0


@reducer(OrderTotal)
class TotalReducer:
    def placed(self, event: OrderPlaced, current: OrderTotal | None) -> OrderTotal | None:
        return OrderTotal(total=(current.total if current else 0.0) + event.total)


@reactor
class OrderNotifier:
    async def placed(self, event: OrderPlaced, context: EventContext) -> None:
        print(f"Order total: {event.total}")


@constraint
class OneOrderPerSource:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique_event_type("one-order-per-source", OrderPlaced)


artifacts = Artifacts.of([OrderPlaced, TotalReducer, OrderNotifier, OneOrderPerSource])
client = ChronicleClient("chronicle://localhost:35000", artifacts=artifacts)
```
