```python
import enum
import uuid
from dataclasses import dataclass

from cratis_chronicle import ConstraintBuilder, EventSequence, constraint, event_type


@event_type
@dataclass
class OrderPlaced:
    customer: str
    idempotency_token: str


@constraint
class UniqueIdempotencyToken:
    def define(self, builder: ConstraintBuilder) -> None:
        builder.unique("unique-idempotency-token").on(OrderPlaced, "idempotency_token")


class PlaceOrderOutcome(enum.Enum):
    PLACED = "placed"
    ALREADY_PLACED = "already-placed"
    FAILED = "failed"


# The caller generates the token once per order and sends the same token on every retry.
# The order's event source id is generated here, so a retry is a different source with the same token.
async def place_order(event_log: EventSequence, customer: str, idempotency_token: str) -> PlaceOrderOutcome:
    result = await event_log.append(uuid.uuid4(), OrderPlaced(customer, idempotency_token))

    if result.constraint_violations:
        return PlaceOrderOutcome.ALREADY_PLACED

    return PlaceOrderOutcome.PLACED if result.is_success else PlaceOrderOutcome.FAILED
```
