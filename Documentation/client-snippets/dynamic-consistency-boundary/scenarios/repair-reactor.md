```python
from dataclasses import dataclass

from cratis_chronicle import EventContext, EventStore, event_type, reactor, read_model, reducer


@event_type
@dataclass
class ConcertAnnounced:
    name: str
    capacity: int


@event_type
@dataclass
class SeatReserved:
    reserved_by: str


@event_type
@dataclass
class ConcertOverbooked:
    excess: int


@read_model(passive=True)
@dataclass
class ConcertSeats:
    capacity: int
    reserved: int = 0


@reducer(ConcertSeats)
class ConcertSeatsReducer:
    def announced(self, event: ConcertAnnounced, current: ConcertSeats | None) -> ConcertSeats:
        return ConcertSeats(event.capacity, current.reserved if current is not None else 0)

    def seat_reserved(self, event: SeatReserved, current: ConcertSeats | None) -> ConcertSeats | None:
        return ConcertSeats(current.capacity, current.reserved + 1) if current is not None else None


@reactor
class OverbookingRepair:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    async def seat_reserved(self, event: SeatReserved, context: EventContext) -> None:
        seats = await self._store.read_models.get_instance_by_key(ConcertSeats, context.event_source_id)
        if seats is not None and seats.reserved > seats.capacity:
            # Append in the handler; Python reactors do not append returned events.
            result = await self._store.event_log.append(
                context.event_source_id, ConcertOverbooked(seats.reserved - seats.capacity)
            )
            result.raise_if_failed()


await store.event_types.register(ConcertAnnounced, SeatReserved, ConcertOverbooked)
await store.reducers.register(ConcertSeatsReducer())
await store.reactors.register(OverbookingRepair(store))
```
