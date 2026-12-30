```python
from decimal import Decimal

from cratis_chronicle import EventStore


class AccountService:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def withdraw(self, account_id: str, amount: Decimal) -> None:
        result = await self._store.event_log.append(account_id, WithdrawalMade(amount))

        if not result.is_success:
            # Decide whether to retry or surface a conflict to the caller.
            ...
```
