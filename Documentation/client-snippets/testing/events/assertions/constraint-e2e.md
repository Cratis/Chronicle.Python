```python
from dataclasses import dataclass
from uuid import uuid4

from cratis_chronicle import ConstraintBuilder, EventStore, concept, constraint, event_type


@concept
@dataclass(frozen=True)
class EmailAddress:
    value: str


@event_type
@dataclass
class AuthorRegisteredWithEmail:
    email: EmailAddress


@constraint
class UniqueAuthorEmail:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("UniqueAuthorEmail").on(AuthorRegisteredWithEmail, "email")


# The store fixture connects to a fresh test event store on a running Chronicle kernel.
async def test_registering_an_author_with_a_taken_email(store: EventStore) -> None:
    await store.event_types.register(AuthorRegisteredWithEmail)
    await store.constraints.register(UniqueAuthorEmail())
    email = EmailAddress("author@example.test")
    first = await store.event_log.append(uuid4(), AuthorRegisteredWithEmail(email))
    first.raise_if_failed()

    result = await store.event_log.append(uuid4(), AuthorRegisteredWithEmail(email))

    assert not result.is_success
    assert any(violation.constraint_name == "UniqueAuthorEmail" for violation in result.constraint_violations)
```
