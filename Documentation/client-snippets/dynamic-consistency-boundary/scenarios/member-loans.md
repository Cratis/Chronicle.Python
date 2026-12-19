```python
from dataclasses import dataclass

from cratis_chronicle import (
    Artifacts,
    ConcurrencyScope,
    EventSequenceNumber,
    EventStore,
    event_type,
    read_model,
    reducer,
)


@event_type
@dataclass
class MemberRegistered:
    name: str


@event_type
@dataclass
class LoanTaken:
    isbn: str


@event_type
@dataclass
class LoanReturned:
    isbn: str


LOAN_EVENTS = (MemberRegistered, LoanTaken, LoanReturned)


@read_model(passive=True)
@dataclass
class MemberLoans:
    active: int = 0


@reducer(MemberLoans)
class MemberLoansReducer:
    def registered(self, event: MemberRegistered, current: MemberLoans | None) -> MemberLoans:
        return current if current is not None else MemberLoans()

    def taken(self, event: LoanTaken, current: MemberLoans | None) -> MemberLoans | None:
        return MemberLoans(current.active + 1) if current is not None else None

    def returned(self, event: LoanReturned, current: MemberLoans | None) -> MemberLoans | None:
        return MemberLoans(current.active - 1) if current is not None else None


async def take_loan(store: EventStore, member_id: str, isbn: str) -> str:
    # A passive read does not supply a guard; capture the matching tail before folding.
    tail = await store.event_log.get_tail_sequence_number(event_source_id=member_id, event_types=LOAN_EVENTS)
    member = await store.read_models.get_instance_by_key(MemberLoans, member_id)
    if member is None:
        return "unknown_member"
    if member.active >= 3:
        return "limit_reached"

    scope = ConcurrencyScope(
        tail, event_types=LOAN_EVENTS, expects_no_matching_event=tail == EventSequenceNumber.UNAVAILABLE
    )
    result = await store.event_log.append(member_id, LoanTaken(isbn), concurrency_scope=scope)
    if result.concurrency_violations:
        return "changed_concurrently"
    return "taken" if result.is_success else "failed"


await store.register(Artifacts.of([*LOAN_EVENTS, MemberLoansReducer]))
```
