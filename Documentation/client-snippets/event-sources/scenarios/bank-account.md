```python
from dataclasses import dataclass
from decimal import Decimal

from cratis_chronicle import (
    AppendResult,
    ConcurrencyDimensions,
    EventSequence,
    EventStreamDefinition,
    event_source,
    event_type,
)


@event_type
@dataclass
class AccountOpened:
    owner: str


@event_type
@dataclass
class IdentityVerified:
    method: str


@event_type
@dataclass
class MoneyDeposited:
    amount: Decimal


@event_type
@dataclass
class MoneyWithdrawn:
    amount: Decimal


@event_source(
    name="Account",
    description="A customer's bank account",
    concurrency=ConcurrencyDimensions.EVENT_SOURCE_ID,
    streams=(
        EventStreamDefinition("Onboarding", "Opening the account and verifying the customer"),
        EventStreamDefinition(
            "Transactions",
            "Deposits and withdrawals, one stream per month",
            ConcurrencyDimensions.EVENT_SOURCE_ID
            | ConcurrencyDimensions.EVENT_STREAM_TYPE
            | ConcurrencyDimensions.EVENT_STREAM_ID,
        ),
    ),
)
class AccountEventSource:
    pass


async def open_account(log: EventSequence, account_id: str, owner: str) -> AppendResult:
    return await log.append(
        account_id, AccountOpened(owner), event_source=AccountEventSource, event_stream="Onboarding"
    )


async def verify_identity(log: EventSequence, account_id: str, method: str) -> AppendResult:
    return await log.append(
        account_id, IdentityVerified(method), event_source=AccountEventSource, event_stream="Onboarding"
    )


async def deposit(log: EventSequence, account_id: str, month: str, amount: Decimal) -> AppendResult:
    return await log.append(
        account_id,
        MoneyDeposited(amount),
        event_source=AccountEventSource,
        event_stream="Transactions",
        event_stream_id=month,
    )
```
