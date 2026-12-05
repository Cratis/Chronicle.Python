```python
from dataclasses import dataclass

from cratis_chronicle import AppendResult, EventStore, event_type


@event_type
@dataclass
class SubjectAuthorRegistered:
    name: str


async def register(store: EventStore, author_id: str, name: str) -> AppendResult:
    # Subject defaults to author_id; encryption keys for any PII on SubjectAuthorRegistered
    # are keyed by author_id.
    return await store.event_log.append(author_id, SubjectAuthorRegistered(name))
```
