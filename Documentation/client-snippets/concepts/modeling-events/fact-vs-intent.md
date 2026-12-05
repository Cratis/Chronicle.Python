```python
from dataclasses import dataclass

from cratis_chronicle import event_type


@dataclass
class ModelingEventsAddress:
    street: str
    city: str


# A fact that happened
@event_type
@dataclass
class ModelingEventsAddressChanged:
    address: ModelingEventsAddress


# An intent (that's a command) or a state blob (that's a read model) — not an event
@event_type
@dataclass
class ModelingEventsUpdateAddress:
    address: ModelingEventsAddress
```
