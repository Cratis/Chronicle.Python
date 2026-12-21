```python
from dataclasses import dataclass

from cratis_chronicle import EventStore, event_type, read_model, reducer


@event_type
@dataclass
class CustomerRegistered:
    name: str


@read_model(passive=True)
@dataclass
class CustomerDetail:
    name: str


@reducer(CustomerDetail)
class CustomerDetailReducer:
    def registered(self, event: CustomerRegistered) -> CustomerDetail:
        return CustomerDetail(name=event.name)


async def get_detail(store: EventStore, customer_id: str) -> CustomerDetail | None:
    # Once CustomerDetailReducer is registered, this folds the customer's events on every read.
    return await store.read_models.get_instance_by_key(CustomerDetail, customer_id)
```
