```python
from dataclasses import dataclass
from typing import cast

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber, event_type


@event_type
@dataclass
class InvoiceCreated:
    number: int
    customer: str


NUMBERING_SOURCE = "invoice-numbering"


async def create_invoice(event_log: EventSequence, customer: str) -> int | None:
    event_types = (InvoiceCreated,)
    # Capture a tail before reading and pass an explicit append guard in Python.
    tail = await event_log.get_tail_sequence_number(event_source_id=NUMBERING_SOURCE, event_types=event_types)
    history = await event_log.get_for_event_source_id(NUMBERING_SOURCE, event_types=event_types)
    number = cast(InvoiceCreated, history[-1].content).number + 1 if history else 1
    scope = ConcurrencyScope(
        tail, event_types=event_types, expects_no_matching_event=tail == EventSequenceNumber.UNAVAILABLE
    )
    result = await event_log.append(NUMBERING_SOURCE, InvoiceCreated(number, customer), concurrency_scope=scope)
    return number if result.is_success else None


await store.event_types.register(InvoiceCreated)
```
