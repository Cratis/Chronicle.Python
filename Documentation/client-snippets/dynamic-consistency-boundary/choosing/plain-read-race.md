```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, ProjectionBuilder, event_type, projection


@event_type
@dataclass
class SeatOpened:
    row: str


@event_type
@dataclass
class SeatClaimed:
    claimed_by: str


@dataclass
class SeatAvailability:
    claims: int = 0


@projection(SeatAvailability)
class SeatAvailabilityProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(SeatOpened)
        builder.from_(SeatClaimed).count("claims")


# Do not use this to make a rule hold. Two requests can both read claims == 0
# and both append. The read guards nothing.
async def claim_seat_with_a_plain_read(store: EventStore, seat_id: str, claimed_by: str) -> bool:
    seat = await store.read_models.get_instance_by_key(SeatAvailability, seat_id)
    if seat is not None and seat.claims > 0:
        return False

    result = await store.event_log.append(seat_id, SeatClaimed(claimed_by))
    return result.is_success
```
