```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, ProjectionBuilder, event_type, projection


@event_type
@dataclass
class ShipmentDispatched:
    carrier: str


@dataclass
class ShipmentState:
    carrier: str = ""


@projection(ShipmentState, id="shipment-state", active=False)
class ShipmentStateProjection:
    def define(self, builder: ProjectionBuilder) -> None:
        builder.from_(ShipmentDispatched)


async def current(store: EventStore, shipment_id: str) -> ShipmentState | None:
    await store.projections.register(ShipmentStateProjection())

    # A passive projection is never materialized - each read computes the instance from its events.
    return await store.read_models.get_instance_by_key(ShipmentState, shipment_id)
```
