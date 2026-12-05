```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import ConcurrencyScope, EventStore, event_type


@event_type
@dataclass
class ConcurrencyMoneyDeposited:
    amount: Decimal


@event_type
@dataclass
class ConcurrencyMoneyWithdrawn:
    amount: Decimal


async def process_transaction(store: EventStore, account_id: str, amount: Decimal) -> None:
    # The Python client has no builder: combine the filters as fields of one ConcurrencyScope.
    concurrency_scope = ConcurrencyScope(
        sequence_number=15,
        event_stream_type="Transactions",
        event_types=(ConcurrencyMoneyDeposited, ConcurrencyMoneyWithdrawn),
    )

    await store.event_log.append(
        account_id,
        ConcurrencyMoneyDeposited(amount),
        concurrency_scope=concurrency_scope,
    )
```
