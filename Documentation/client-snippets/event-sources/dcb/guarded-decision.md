```python
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from cratis_chronicle import (
    ConcurrencyDimensions,
    ConcurrencyScope,
    EventSequence,
    EventSequenceNumber,
    EventStreamDefinition,
    event_source,
    event_type,
)
from cratis_chronicle.event_sources import event_source_definition_of


@event_type
@dataclass
class MoneyWithdrawn:
    amount: Decimal


TRANSACTIONS = EventStreamDefinition(
    "Transactions",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID
    | ConcurrencyDimensions.EVENT_STREAM_TYPE
    | ConcurrencyDimensions.EVENT_STREAM_ID,
)


@event_source(name="Account", concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID, streams=(TRANSACTIONS,))
class AccountEventSource:
    pass


class WithdrawOutcome(Enum):
    WITHDRAWN = "withdrawn"
    LIMIT_REACHED = "limit_reached"
    CHANGED_CONCURRENTLY = "changed_concurrently"
    FAILED = "failed"


async def withdraw(log: EventSequence, account_id: str, month: str, amount: Decimal) -> WithdrawOutcome:
    account = event_source_definition_of(AccountEventSource)
    # This explicit scope checks the append position, not revisions or redactions.
    tail = await log.get_tail_sequence_number(
        event_source_id=account_id,
        event_source_type=account.name,
        event_stream_type=TRANSACTIONS.name,
        event_stream_id=month,
        event_types=(MoneyWithdrawn,),
    )
    empty = tail == EventSequenceNumber.UNAVAILABLE
    if not empty:
        withdrawals = await log.get_for_event_source_id(
            account_id,
            event_source_type=account.name,
            event_stream_type=TRANSACTIONS.name,
            event_stream_id=month,
            event_types=(MoneyWithdrawn,),
        )
        if sum(entry.context.sequence_number <= tail for entry in withdrawals) >= 5:
            return WithdrawOutcome.LIMIT_REACHED

    result = await log.append(
        account_id,
        MoneyWithdrawn(amount),
        event_source=account,
        event_stream=TRANSACTIONS.name,
        event_stream_id=month,
        concurrency_scope=ConcurrencyScope(
            sequence_number=tail,
            event_source_type=account.name,
            event_stream_type=TRANSACTIONS.name,
            event_stream_id=month,
            event_types=(MoneyWithdrawn,),
            expects_no_matching_event=empty,
        ),
    )
    if result.concurrency_violations:
        return WithdrawOutcome.CHANGED_CONCURRENTLY
    return WithdrawOutcome.WITHDRAWN if result.is_success else WithdrawOutcome.FAILED
```
