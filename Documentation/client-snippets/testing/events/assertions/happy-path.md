```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import ConstraintBuilder, EventStore, constraint, event_type


@event_type
@dataclass
class AuthorRegistered:
    name: str


@constraint
class UniqueAuthorName:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueAuthorName").on(AuthorRegistered, "name")


# The store fixture supplies a fresh event log on a running Chronicle kernel.
async def test_registering_an_author(store: EventStore) -> None:
    await store.event_types.register(AuthorRegistered)
    await store.constraints.register(UniqueAuthorName())
    result = await store.event_log.append(uuid4(), AuthorRegistered("Jane Smith"))

    assert result.is_success
```
