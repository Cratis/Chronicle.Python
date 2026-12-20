```python
from decimal import Decimal

from cratis_chronicle import ConcurrencyScope, EventSequenceNumber, EventStore, UnknownEventStreamError


async def withdraw(store: EventStore, account_id: str, month: str, amount: Decimal) -> bool:
    definition = store.event_sources.get("Account")
    transactions = definition.stream("Transactions")
    if transactions is None:
        raise UnknownEventStreamError("Account does not define the Transactions stream")

    log = store.event_log
    # This explicit scope checks the append position, not revisions or redactions.
    tail = await log.get_tail_sequence_number(
        event_source_id=account_id,
        event_source_type=definition.name,
        event_stream_type=transactions.name,
        event_stream_id=month,
        event_types=(MoneyWithdrawn,),
    )
    empty = tail == EventSequenceNumber.UNAVAILABLE
    total = Decimal(0)
    if not empty:
        withdrawals = await log.get_for_event_source_id(
            account_id,
            event_source_type=definition.name,
            event_stream_type=transactions.name,
            event_stream_id=month,
            event_types=(MoneyWithdrawn,),
        )
        total = sum(
            (entry.content.amount for entry in withdrawals if entry.context.sequence_number <= tail), Decimal(0)
        )
    if total + amount > Decimal(5000):
        return False

    result = await log.append(
        account_id,
        MoneyWithdrawn(amount),
        event_source=definition,
        event_stream=transactions.name,
        event_stream_id=month,
        concurrency_scope=ConcurrencyScope(
            sequence_number=tail,
            event_source_type=definition.name,
            event_stream_type=transactions.name,
            event_stream_id=month,
            event_types=(MoneyWithdrawn,),
            expects_no_matching_event=empty,
        ),
    )
    return result.is_success
```
