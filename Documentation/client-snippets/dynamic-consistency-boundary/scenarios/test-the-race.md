```python
from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber


async def second_writer_is_rejected(event_log: EventSequence, member_id: str) -> bool:
    # Use an explicit scope with the registered member and event types from the loan example.
    tail = await event_log.get_tail_sequence_number(event_source_id=member_id, event_types=LOAN_EVENTS)
    if tail == EventSequenceNumber.UNAVAILABLE:
        raise ValueError("The test member must already be registered.")

    competing = await event_log.append(member_id, LoanTaken("978-0-13-468599-1"))
    competing.raise_if_failed()
    result = await event_log.append(
        member_id, LoanTaken("978-0-596-52068-7"), concurrency_scope=ConcurrencyScope(tail, event_types=LOAN_EVENTS)
    )
    return bool(result.concurrency_violations)
```
