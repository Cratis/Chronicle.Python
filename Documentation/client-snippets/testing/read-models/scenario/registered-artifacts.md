```python
from dataclasses import dataclass

from cratis_chronicle import Artifacts, event_type, from_event


@event_type
@dataclass(frozen=True)
class ShipmentDispatched:
    carrier: str


@from_event(ShipmentDispatched)
@dataclass
class DeliveryStatus:
    id: str = ""
    carrier: str = ""


# The client uses this discovery at store creation when no catalog is supplied.
artifacts = Artifacts.discover()
assert ShipmentDispatched in artifacts.event_types
assert DeliveryStatus in artifacts.projections
print([reactor_type.__name__ for reactor_type in artifacts.reactors])
```
