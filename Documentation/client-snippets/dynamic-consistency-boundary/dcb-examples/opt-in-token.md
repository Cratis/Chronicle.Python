```python
from dataclasses import dataclass
from datetime import datetime
from hmac import compare_digest

from cratis_chronicle import ConcurrencyScope, EventSequence, EventSequenceNumber, event_type


@event_type
@dataclass
class SignUpInitiated:
    token_hash: str
    expires_at: datetime


@event_type
@dataclass
class SignUpConfirmed:
    pass


async def confirm_sign_up(event_log: EventSequence, sign_up_id: str, token_hash: str, now: datetime) -> str:
    event_types = (SignUpInitiated, SignUpConfirmed)
    # Capture a tail before reading and pass an explicit append guard in Python.
    tail = await event_log.get_tail_sequence_number(event_source_id=sign_up_id, event_types=event_types)
    if tail == EventSequenceNumber.UNAVAILABLE:
        return "unknown_sign_up"

    pending: SignUpInitiated | None = None
    for entry in await event_log.get_for_event_source_id(sign_up_id, event_types=event_types):
        if isinstance(entry.content, SignUpConfirmed):
            return "already_confirmed"
        if isinstance(entry.content, SignUpInitiated):
            pending = entry.content
    if pending is None:
        return "unknown_sign_up"
    if not compare_digest(pending.token_hash.encode(), token_hash.encode()):
        return "wrong_token"
    if pending.expires_at < now:
        return "expired"

    result = await event_log.append(
        sign_up_id, SignUpConfirmed(), concurrency_scope=ConcurrencyScope(tail, event_types=event_types)
    )
    if result.concurrency_violations:
        return "changed_concurrently"
    return "confirmed" if result.is_success else "failed"


await store.event_types.register(SignUpInitiated, SignUpConfirmed)
```
