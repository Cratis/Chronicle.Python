```python
from dataclasses import dataclass

from cratis_chronicle import ProjectionBuilder, event_type, projection


@event_type
@dataclass
class DecFunctionsTransaction:
    amount: float


@dataclass
class DecFunctionsTransactionSummary:
    transaction_count: int = 0
    total_amount: float = 0.0
    processed_events: int = 0


@projection(DecFunctionsTransactionSummary)
class DecFunctionsTransactionSummaryProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        (
            builder.from_(DecFunctionsTransaction)
            .count("transaction_count")
            .add("total_amount", from_="amount")
            .increment("processed_events")
        )
```
