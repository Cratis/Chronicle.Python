```python
from dataclasses import dataclass

from cratis_chronicle import concept, event_type


@concept
@dataclass(frozen=True)
class ModelingEventsCustomerName:
    value: str


@concept
@dataclass(frozen=True)
class ModelingEventsEmail:
    value: str


@concept
@dataclass(frozen=True)
class ModelingEventsDeactivationReason:
    value: str


@dataclass
class ModelingEventsCustomerAddress:
    street: str
    city: str


# One event trying to be everything — consumers must guess what changed
@event_type
@dataclass
class ModelingEventsCustomerUpdated:
    name: str | None
    address: ModelingEventsCustomerAddress | None
    email: ModelingEventsEmail | None
    deactivated: bool | None


# Distinct facts — each consumer subscribes to exactly what it cares about
@event_type
@dataclass
class ModelingEventsCustomerRenamed:
    name: ModelingEventsCustomerName


@event_type
@dataclass
class ModelingEventsCustomerAddressChanged:
    address: ModelingEventsCustomerAddress


@event_type
@dataclass
class ModelingEventsCustomerDeactivated:
    reason: ModelingEventsDeactivationReason
```
