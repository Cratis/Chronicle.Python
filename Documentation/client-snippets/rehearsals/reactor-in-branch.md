```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import EventContext, event_type, reactor, runs_in_branch


@event_type
@dataclass
class QuoteRequested:
    amount: Decimal


@runs_in_branch("Simulation")
@reactor
class QuoteCalculator:
    async def quote_requested(self, event: QuoteRequested, context: EventContext) -> None: ...
```
